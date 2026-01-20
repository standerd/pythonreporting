import streamlit as st
from dashboard.loaders import load_tables
from dashboard.sections import (
    render_header_tiles,
    render_trend_section,
    render_mix_section,
    render_rankings_section,
    render_exceptions_section,
)

st.set_page_config(page_title="Contoso CFO Pack", layout="wide")


def main() -> None:
    st.title("Contoso CFO Pack")

    tables = load_tables()

    if tables["monthly"].empty:
        st.error(
            "reports/kpi_monthly.csv not found or empty. Run: python src/03_build_cfo_pack.py"
        )
        return

    render_header_tiles(tables["monthly"])
    st.divider()

    render_trend_section(tables["monthly"])
    st.divider()

    render_mix_section(tables["category"], tables["subcategory"])
    st.divider()

    render_rankings_section(tables["stores"], tables["products"], tables["customers"])
    render_exceptions_section(tables["exceptions"])


if __name__ == "__main__":
    main()
