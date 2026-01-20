import pandas as pd


def style_kpis(df: pd.DataFrame) -> "pd.io.formats.style.Styler":
    """
    Pretty formatting for tables. Returns a pandas Styler,
    which Streamlit can render nicely.
    """
    fmt = {}

    # Money-like columns
    for col in ["revenue", "gp", "cogs"]:
        if col in df.columns:
            fmt[col] = "{:,.0f}"

    # Counts / quantities
    for col in ["orders", "lines", "units", "Quantity"]:
        if col in df.columns:
            fmt[col] = "{:,.0f}"

    # Percentages
    if "margin_pct" in df.columns:
        fmt["margin_pct"] = "{:.1%}"
    if "rev_share" in df.columns:
        fmt["rev_share"] = "{:.2%}"

    return df.style.format(fmt)
