from pathlib import Path
import pandas as pd

RAW = Path("data/raw/contoso_2m")
sales_files = sorted((RAW / "sales").glob("*.csv"))
if not sales_files:
    raise SystemExit("No sales files found under data/raw/contoso_2m/sales")

df = pd.read_csv(sales_files[0], nrows=15)

print("\n--- SAMPLE LOADED ---")
print("File:", sales_files[0].name)
print("Shape (rows, cols):", df.shape)
print("\nColumns:")
print(list(df.columns))
print("\nDtypes:")
print(df.dtypes)
print("\nHead(15):")
print(df.head(15))
