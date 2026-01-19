from pathlib import Path
import pandas as pd

RAW = Path("data/raw/contoso_2m")

print("Raw folder exists:", RAW.exists())
print(RAW)
print("Top-level files:", [p.name for p in RAW.glob("*")][:20])

# Show headers of key dimension files (no Excel needed)
for name in ["product.csv", "store.csv", "date.csv", "currencyexchange.csv"]:
    p = RAW / name
    if p.exists():
        header = pd.read_csv(p, nrows=0).columns.tolist()
        print(f"\n{name} columns ({len(header)}):")
        print(header)
    else:
        print(f"\n{name} not found (ok if not generated).")

# Check sales files count
sales_dir = RAW / "sales"
sales_files = sorted(sales_dir.glob("*.csv")) if sales_dir.exists() else []
print(f"\nSales files: {len(sales_files)}")
if sales_files:
    # Read a small sample from first sales file
    s = pd.read_csv(sales_files[0], nrows=10)
    print("\nSample sales rows:")
    print(s.head())
    print("\nSales columns:")
    print(list(s.columns))
