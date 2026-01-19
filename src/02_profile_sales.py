from pathlib import Path
import pandas as pd

RAW = Path("data/raw/contoso_2m")
OUT = Path("reports")
OUT.mkdir(parents=True, exist_ok=True)

sales_dir = RAW / "sales"
sales_files = sorted(sales_dir.glob("*.csv"))
if not sales_files:
    raise SystemExit("No sales CSV files found in data/raw/contoso_2m/sales/")

# Load only what we need (keeps memory sane)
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

frames = []
for f in sales_files:
    df = pd.read_csv(f, usecols=usecols, dtype=dtype, engine="c", low_memory=True)
    frames.append(df)

sales = pd.concat(frames, ignore_index=True)

# Parse dates
sales["OrderDate"] = pd.to_datetime(sales["OrderDate"], errors="coerce")
sales["DeliveryDate"] = pd.to_datetime(sales["DeliveryDate"], errors="coerce")

# Numeric coercion (safe)
for col in ["NetPrice", "UnitCost", "ExchangeRate"]:
    sales[col] = pd.to_numeric(sales[col], errors="coerce")

# Derived measures (local + base)
sales["revenue_local"] = sales["NetPrice"] * sales["Quantity"]
sales["cogs_local"] = sales["UnitCost"] * sales["Quantity"]
sales["gp_local"] = (sales["NetPrice"] - sales["UnitCost"]) * sales["Quantity"]

sales["revenue_base"] = sales["revenue_local"] * sales["ExchangeRate"]
sales["cogs_base"] = sales["cogs_local"] * sales["ExchangeRate"]
sales["gp_base"] = sales["gp_local"] * sales["ExchangeRate"]

# ---------- Data quality profile ----------
profile_rows = []
for col in usecols + ["revenue_local", "gp_local", "revenue_base", "gp_base"]:
    s = sales[col]
    profile_rows.append(
        {
            "column": col,
            "dtype": str(s.dtype),
            "missing_pct": float(s.isna().mean()),
            "min": float(s.min()) if pd.api.types.is_numeric_dtype(s) else None,
            "max": float(s.max()) if pd.api.types.is_numeric_dtype(s) else None,
        }
    )

profile = pd.DataFrame(profile_rows).sort_values("missing_pct", ascending=False)
profile.to_csv(OUT / "sales_profile.csv", index=False)

# ---------- Starter CFO tables ----------
# Monthly trend (base currency)
sales["YearMonth"] = sales["OrderDate"].dt.to_period("M").astype(str)

monthly = sales.groupby("YearMonth", as_index=False).agg(
    revenue=("revenue_base", "sum"),
    gp=("gp_base", "sum"),
    orders=("OrderKey", "nunique"),
    lines=("LineNumber", "count"),
    units=("Quantity", "sum"),
)
monthly["margin_pct"] = monthly["gp"] / monthly["revenue"]
monthly.to_csv(OUT / "kpi_monthly.csv", index=False)

# Top stores (needs store.csv later, but we can rank by StoreKey now)
top_stores = sales.groupby("StoreKey", as_index=False).agg(
    revenue=("revenue_base", "sum"),
    gp=("gp_base", "sum"),
    orders=("OrderKey", "nunique"),
)
top_stores["margin_pct"] = top_stores["gp"] / top_stores["revenue"]
top_stores = top_stores.sort_values("revenue", ascending=False).head(50)
top_stores.to_csv(OUT / "top_stores_key_only.csv", index=False)

print("DONE.")
print(f"Wrote: {OUT / 'sales_profile.csv'}")
print(f"Wrote: {OUT / 'kpi_monthly.csv'}")
print(f"Wrote: {OUT / 'top_stores_key_only.csv'}")
print(f"Rows loaded: {len(sales):,}")
print("Date range:", sales["OrderDate"].min(), "to", sales["OrderDate"].max())
