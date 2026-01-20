from __future__ import annotations

from pathlib import Path
import pandas as pd


RAW = Path("data/raw/contoso_2m")
REPORTS = Path("reports")
REPORTS.mkdir(parents=True, exist_ok=True)

SALES_DIR = RAW / "sales"

# ---- Load dimensions (small enough to load fully) ----
product = pd.read_csv(RAW / "product.csv")
store = pd.read_csv(RAW / "store.csv")

if "ProductKey" not in product.columns:
    raise SystemExit("product.csv must contain ProductKey")
if "StoreKey" not in store.columns:
    raise SystemExit("store.csv must contain StoreKey")

# Keep only useful columns (safe if some missing)
product_cols = [
    c
    for c in ["ProductKey", "ProductName", "Brand", "CategoryName", "SubCategoryName"]
    if c in product.columns
]
product = product[product_cols]

store_cols = [
    c
    for c in ["StoreKey", "StoreName", "Country", "City", "State", "Region"]
    if c in store.columns
]
store = store[store_cols]

# ---- Aggregators (accumulate across chunks/files) ----
monthly_agg = None
category_agg = None
subcategory_agg = None
store_agg = None
product_agg = None
customer_agg = None

neg_margin_samples: list[pd.DataFrame] = []
NEG_SAMPLE_LIMIT = 2000


def add_agg(
    base: pd.DataFrame | None, inc: pd.DataFrame, keys: list[str]
) -> pd.DataFrame:
    """
    Outer-add numeric columns for grouped tables (sums across chunks).
    Works well for "sum-able" metrics.
    """
    if base is None:
        return inc

    base = base.set_index(keys)
    inc = inc.set_index(keys)

    out = base.add(inc, fill_value=0)
    out = out.reset_index()
    return out


sales_files = sorted(SALES_DIR.glob("*.csv"))
if not sales_files:
    raise SystemExit("No sales CSV files found in data/raw/contoso_2m/sales/")

usecols = [
    "OrderKey",
    "LineNumber",
    "OrderDate",
    "DeliveryDate",
    "CustomerKey",
    "StoreKey",
    "ProductKey",
    "Quantity",
    "NetPrice",
    "UnitCost",
    "CurrencyCode",
    "ExchangeRate",
]

dtype = {
    "OrderKey": "int64",
    "LineNumber": "int32",
    "CustomerKey": "int64",
    "StoreKey": "int64",
    "ProductKey": "int64",
    "Quantity": "int32",
    "CurrencyCode": "string",
}

CHUNKSIZE = 250_000

for f in sales_files:
    for chunk in pd.read_csv(
        f,
        usecols=usecols,
        dtype=dtype,
        chunksize=CHUNKSIZE,
        engine="c",
        low_memory=True,
    ):
        # --- parse dates ---
        chunk["OrderDate"] = pd.to_datetime(chunk["OrderDate"], errors="coerce")
        chunk["DeliveryDate"] = pd.to_datetime(chunk["DeliveryDate"], errors="coerce")

        # --- numeric coercion ---
        for col in ["NetPrice", "UnitCost", "ExchangeRate"]:
            chunk[col] = pd.to_numeric(chunk[col], errors="coerce")

        # --- derived measures (local + base) ---
        chunk["revenue_local"] = chunk["NetPrice"] * chunk["Quantity"]
        chunk["gp_local"] = (chunk["NetPrice"] - chunk["UnitCost"]) * chunk["Quantity"]

        chunk["revenue_base"] = chunk["revenue_local"] * chunk["ExchangeRate"]
        chunk["gp_base"] = chunk["gp_local"] * chunk["ExchangeRate"]

        # ============================================================
        # FIX: Canonical month keys at the source (no month-name sorting)
        # YearMonthKey: "YYYY-MM"
        # YearMonthStart: datetime at first day of month
        # ============================================================
        chunk["YearMonthStart"] = chunk["OrderDate"].dt.to_period("M").dt.to_timestamp()
        chunk["YearMonthKey"] = chunk["YearMonthStart"].dt.strftime("%Y-%m")

        # ---- Monthly (executive trend) from the fact table directly ----
        m = chunk.groupby(["YearMonthStart", "YearMonthKey"], as_index=False).agg(
            revenue=("revenue_base", "sum"),
            gp=("gp_base", "sum"),
            orders=("OrderKey", "nunique"),
            units=("Quantity", "sum"),
            lines=("LineNumber", "count"),
        )
        monthly_agg = add_agg(monthly_agg, m, ["YearMonthStart", "YearMonthKey"])

        # ---- Join dimensions for mix / rankings ----
        merged = chunk.merge(product, on="ProductKey", how="left").merge(
            store, on="StoreKey", how="left"
        )

        # Category mix (top-level)
        if "CategoryName" in merged.columns:
            c = merged.groupby(["CategoryName"], as_index=False).agg(
                revenue=("revenue_base", "sum"),
                gp=("gp_base", "sum"),
                units=("Quantity", "sum"),
            )
            category_agg = add_agg(category_agg, c, ["CategoryName"])

        # Subcategory mix (more detailed)
        if "SubCategoryName" in merged.columns:
            sc = merged.groupby(["SubCategoryName"], as_index=False).agg(
                revenue=("revenue_base", "sum"),
                gp=("gp_base", "sum"),
                units=("Quantity", "sum"),
            )
            subcategory_agg = add_agg(subcategory_agg, sc, ["SubCategoryName"])

        # Store performance (include available descriptive fields)
        store_keys = ["StoreKey"]
        for extra in ["StoreName", "Country", "City", "State", "Region"]:
            if extra in merged.columns:
                store_keys.append(extra)

        s = merged.groupby(store_keys, as_index=False).agg(
            revenue=("revenue_base", "sum"),
            gp=("gp_base", "sum"),
            orders=("OrderKey", "nunique"),
        )
        store_agg = add_agg(store_agg, s, store_keys)

        # Product performance (include available descriptive fields)
        prod_keys = ["ProductKey"]
        for extra in ["ProductName", "Brand", "CategoryName", "SubCategoryName"]:
            if extra in merged.columns:
                prod_keys.append(extra)

        p = merged.groupby(prod_keys, as_index=False).agg(
            revenue=("revenue_base", "sum"),
            gp=("gp_base", "sum"),
            units=("Quantity", "sum"),
        )
        product_agg = add_agg(product_agg, p, prod_keys)

        # Customer concentration (no need to load customer.csv)
        cust = merged.groupby(["CustomerKey"], as_index=False).agg(
            revenue=("revenue_base", "sum"),
            gp=("gp_base", "sum"),
            orders=("OrderKey", "nunique"),
        )
        customer_agg = add_agg(customer_agg, cust, ["CustomerKey"])

        # Exceptions: negative margin rows (sample)
        neg = merged[merged["gp_base"] < 0][
            [
                c
                for c in [
                    "OrderKey",
                    "LineNumber",
                    "OrderDate",
                    "CustomerKey",
                    "StoreKey",
                    "ProductKey",
                    "Quantity",
                    "NetPrice",
                    "UnitCost",
                    "CurrencyCode",
                    "ExchangeRate",
                    "revenue_base",
                    "gp_base",
                    "ProductName",
                    "CategoryName",
                    "SubCategoryName",
                    "StoreName",
                ]
                if c in merged.columns
            ]
        ]

        if not neg.empty and sum(len(x) for x in neg_margin_samples) < NEG_SAMPLE_LIMIT:
            remaining = NEG_SAMPLE_LIMIT - sum(len(x) for x in neg_margin_samples)
            neg_margin_samples.append(neg.head(remaining))


# ---- Save outputs ----
def add_margin(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["margin_pct"] = df["gp"] / df["revenue"]
    return df


# Monthly (sorted correctly by YearMonthStart)
monthly = add_margin(monthly_agg)
monthly["YearMonthStart"] = pd.to_datetime(monthly["YearMonthStart"], errors="coerce")
monthly = monthly.sort_values("YearMonthStart")

monthly_out_cols = [
    "YearMonthKey",
    "YearMonthStart",
    "revenue",
    "gp",
    "margin_pct",
    "orders",
    "units",
    "lines",
]
monthly[monthly_out_cols].to_csv(REPORTS / "kpi_monthly.csv", index=False)

# Category
if category_agg is not None:
    category = add_margin(category_agg).sort_values("revenue", ascending=False)
    category.to_csv(REPORTS / "kpi_category.csv", index=False)

# Subcategory
if subcategory_agg is not None:
    subcategory = add_margin(subcategory_agg).sort_values("revenue", ascending=False)
    subcategory.to_csv(REPORTS / "kpi_subcategory.csv", index=False)

# Store
store_out = add_margin(store_agg).sort_values("revenue", ascending=False)
store_out.to_csv(REPORTS / "kpi_store.csv", index=False)

# Product
product_out = add_margin(product_agg).sort_values("revenue", ascending=False)
product_out.to_csv(REPORTS / "kpi_product.csv", index=False)

# Customer concentration
customer_out = add_margin(customer_agg).sort_values("revenue", ascending=False)

TOP_N = 50
total_rev = customer_out["revenue"].sum()
top = customer_out.head(TOP_N).copy()
top["rev_share"] = top["revenue"] / total_rev if total_rev else 0
top.to_csv(REPORTS / "kpi_customer_top50.csv", index=False)

# Negative margin sample
if neg_margin_samples:
    neg_out = pd.concat(neg_margin_samples, ignore_index=True)
    neg_out.to_csv(REPORTS / "exceptions_negative_margin_sample.csv", index=False)

print("DONE: CFO pack tables written to reports/")
print(" - kpi_monthly.csv (YearMonthKey + YearMonthStart are now canonical)")
print(" - kpi_store.csv")
print(" - kpi_product.csv")
print(" - kpi_customer_top50.csv")
if category_agg is not None:
    print(" - kpi_category.csv")
if subcategory_agg is not None:
    print(" - kpi_subcategory.csv")
if neg_margin_samples:
    print(" - exceptions_negative_margin_sample.csv")
