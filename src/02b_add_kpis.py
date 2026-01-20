from pathlib import Path
import pandas as pd

RAW = Path("data/raw/contoso_2m")
sales_files = sorted((RAW / "sales").glob("*.csv"))
df = pd.read_csv(sales_files[0], nrows=15)

# Convert types (so we don't do math on strings)
for col in ["NetPrice", "UnitCost", "ExchangeRate"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")
df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")

# KPI / derived columns (Excel-style formula columns)
df["revenue_local"] = df["NetPrice"] * df["Quantity"]
df["cogs_local"] = df["UnitCost"] * df["Quantity"]
df["gp_local"] = (df["NetPrice"] - df["UnitCost"]) * df["Quantity"]

df["revenue_base"] = df["revenue_local"] * df["ExchangeRate"]
df["gp_base"] = df["gp_local"] * df["ExchangeRate"]

print("\n--- KPI COLUMNS ADDED (15 rows) ---")
cols = [
    "OrderKey",
    "LineNumber",
    "OrderDate",
    "Quantity",
    "NetPrice",
    "UnitCost",
    "revenue_local",
    "gp_local",
    "CurrencyCode",
    "ExchangeRate",
    "revenue_base",
    "gp_base",
]
print(df[cols].head(15))

print("\nTotals on this 15-row sample:")
print("Revenue (local):", df["revenue_local"].sum())
print("GP (local):", df["gp_local"].sum())
print("Revenue (base):", df["revenue_base"].sum())
print("GP (base):", df["gp_base"].sum())
