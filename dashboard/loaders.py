from pathlib import Path
import pandas as pd
import streamlit as st

REPORTS = Path("reports")


@st.cache_data
def _read_csv(name: str) -> pd.DataFrame:
    path = REPORTS / name
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def load_tables() -> dict[str, pd.DataFrame]:
    monthly = _read_csv("kpi_monthly.csv")
    stores = _read_csv("kpi_store.csv")
    products = _read_csv("kpi_product.csv")
    customers = _read_csv("kpi_customer_top50.csv")
    category = _read_csv("kpi_category.csv")
    subcategory = _read_csv("kpi_subcategory.csv")
    exceptions = _read_csv("exceptions_negative_margin_sample.csv")

    # Canonical month parsing (expected fields from our fixed build script)
    if not monthly.empty:
        if "YearMonthStart" in monthly.columns:
            monthly["YearMonthStart"] = pd.to_datetime(
                monthly["YearMonthStart"], errors="coerce"
            )
            monthly = monthly.dropna(subset=["YearMonthStart"]).sort_values(
                "YearMonthStart"
            )
        # If YearMonthKey exists, keep as display string
        if "YearMonthKey" in monthly.columns:
            monthly["YearMonthKey"] = monthly["YearMonthKey"].astype(str)

    return {
        "monthly": monthly,
        "stores": stores,
        "products": products,
        "customers": customers,
        "category": category,
        "subcategory": subcategory,
        "exceptions": exceptions,
    }
