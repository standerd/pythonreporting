from pathlib import Path
import pandas as pd

RAW = Path("data/raw/contoso_2m")
sales_files = sorted((RAW / "sales").glob("*.csv"))

# Load a bigger sample for grouping (still fast)
df = pd.read_csv(sales_files[0], nrows=20000)

# Parse date and numeric
df["OrderDate"] = pd.to_datetime(df["OrderDate"], errors="coerce")
for col in ["NetPrice", "UnitCost", "ExchangeRate"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")
df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")

df["revenue_base"] = (df["NetPrice"] * df["Quantity"]) * df["ExchangeRate"]
df["gp_base"] = ((df["NetPrice"] - df["UnitCost"]) * df["Quantity"]) * df[
    "ExchangeRate"
]

# Create a YearMonth column (like a pivot table row label)
df["YearMonth"] = df["OrderDate"].dt.to_period("M").astype(str)

monthly = df.groupby("YearMonth", as_index=False).agg(
    revenue=("revenue_base", "sum"),
    gp=("gp_base", "sum"),
    orders=("OrderKey", "nunique"),
    units=("Quantity", "sum"),
)

monthly["margin_pct"] = monthly["gp"] / monthly["revenue"]

print("\n--- MONTHLY PIVOT (sample of 20k rows from 1 file) ---")
print(monthly.head(15))
print("\nRows in monthly table:", len(monthly))
