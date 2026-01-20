import pandas as pd
import streamlit as st
import plotly.express as px

from dashboard.formatters import style_kpis


def render_header_tiles(monthly: pd.DataFrame) -> None:
    latest = monthly.tail(1).iloc[0]

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Latest Month", str(latest.get("YearMonthKey", "")))
    c2.metric("Revenue", f'{latest["revenue"]:,.0f}')
    c3.metric("Gross Profit", f'{latest["gp"]:,.0f}')
    c4.metric("Margin %", f'{latest["margin_pct"]*100:,.1f}%')
    c5.metric("Orders", f'{int(latest["orders"]):,}')


def render_trend_section(monthly: pd.DataFrame) -> None:
    st.subheader("Monthly Trend (Chronological)")

    # Date range filter
    min_dt = monthly["YearMonthStart"].min()
    max_dt = monthly["YearMonthStart"].max()
    start_dt, end_dt = st.slider(
        "Select date range",
        min_value=min_dt.to_pydatetime(),
        max_value=max_dt.to_pydatetime(),
        value=(min_dt.to_pydatetime(), max_dt.to_pydatetime()),
    )

    m = monthly[
        (monthly["YearMonthStart"] >= pd.to_datetime(start_dt))
        & (monthly["YearMonthStart"] <= pd.to_datetime(end_dt))
    ].copy()
    m = m.sort_values("YearMonthStart")

    # --- MoM / YoY calculations ---
    m["revenue_mom_pct"] = m["revenue"].pct_change(1)
    m["revenue_yoy_pct"] = m["revenue"].pct_change(12)

    m["gp_mom_pct"] = m["gp"].pct_change(1)
    m["gp_yoy_pct"] = m["gp"].pct_change(12)

    # Latest period in the filtered range
    latest = m.tail(1).iloc[0]

    # --- KPI tiles for changes ---
    t1, t2, t3, t4 = st.columns(4)
    t1.metric(
        "Revenue (latest month)",
        f'{latest["revenue"]:,.0f}',
        delta=(
            None
            if pd.isna(latest["revenue_mom_pct"])
            else f'{latest["revenue_mom_pct"]*100:,.1f}% MoM'
        ),
    )
    t2.metric(
        "Revenue YoY",
        " ",
        delta=(
            None
            if pd.isna(latest["revenue_yoy_pct"])
            else f'{latest["revenue_yoy_pct"]*100:,.1f}% YoY'
        ),
    )

    t3.metric(
        "GP (latest month)",
        f'{latest["gp"]:,.0f}',
        delta=(
            None
            if pd.isna(latest["gp_mom_pct"])
            else f'{latest["gp_mom_pct"]*100:,.1f}% MoM'
        ),
    )
    t4.metric(
        "GP YoY",
        " ",
        delta=(
            None
            if pd.isna(latest["gp_yoy_pct"])
            else f'{latest["gp_yoy_pct"]*100:,.1f}% YoY'
        ),
    )

    # --- Trend chart ---
    fig = px.line(
        m,
        x="YearMonthStart",
        y=["revenue", "gp"],
        labels={"value": "Amount", "variable": "Metric", "YearMonthStart": "Month"},
        markers=False,
    )
    fig.update_layout(hovermode="x unified", legend_title_text="")
    st.plotly_chart(fig, use_container_width=True)

    # --- Table with MoM/YoY ---
    with st.expander("Show monthly table (filtered)"):
        show = m.copy()
        # Keep it readable
        cols = [
            "YearMonthKey",
            "revenue",
            "gp",
            "margin_pct",
            "orders",
            "revenue_mom_pct",
            "revenue_yoy_pct",
            "gp_mom_pct",
            "gp_yoy_pct",
        ]
        cols = [c for c in cols if c in show.columns]
        show = show[cols].tail(36)

        # Format: add % formatting via style_kpis + extra columns
        styler = style_kpis(show)
        pct_cols = [
            c
            for c in ["revenue_mom_pct", "revenue_yoy_pct", "gp_mom_pct", "gp_yoy_pct"]
            if c in show.columns
        ]
        if pct_cols:
            styler = styler.format({c: "{:.1%}" for c in pct_cols})

        st.dataframe(styler, use_container_width=True)


def render_mix_section(category: pd.DataFrame, subcategory: pd.DataFrame) -> None:
    left, right = st.columns([1, 1])

    with left:
        st.subheader("Revenue Mix")

        # Choose level
        options = []
        if not category.empty and "CategoryName" in category.columns:
            options.append("Category")
        if not subcategory.empty and "SubCategoryName" in subcategory.columns:
            options.append("Subcategory")

        if not options:
            st.warning(
                "No mix tables found yet. Re-run: python src/03_build_cfo_pack.py"
            )
            return

        level = st.radio("Mix level", options=options, horizontal=True)

        # Choose Top N for subcategory; for category we usually show all
        if level == "Subcategory":
            top_n = st.slider("Top N", min_value=5, max_value=30, value=15, step=1)
            mix = subcategory.sort_values("revenue", ascending=False).head(top_n).copy()
            name_col = "SubCategoryName"
            title = f"Top {top_n} Subcategories by Revenue"
        else:
            mix = category.sort_values("revenue", ascending=False).copy()
            name_col = "CategoryName"
            title = "All Categories by Revenue"

        # Optional filter by a single selected category (only useful when looking at subcategories)
        if level == "Subcategory" and "CategoryName" in subcategory.columns:
            cat_list = sorted(
                [c for c in subcategory["CategoryName"].dropna().unique()]
            )
            chosen = st.selectbox(
                "Filter Subcategories by Category (optional)", ["(All)"] + cat_list
            )
            if chosen != "(All)":
                mix = (
                    subcategory[subcategory["CategoryName"] == chosen]
                    .sort_values("revenue", ascending=False)
                    .head(top_n)
                    .copy()
                )
                title = f"Top {top_n} Subcategories in {chosen}"

        fig = px.bar(
            mix,
            x=name_col,
            y="revenue",
            hover_data={
                name_col: True,
                "revenue": ":,.0f",
                "gp": ":,.0f",
                "margin_pct": ":.1%",
            },
            title=title,
        )
        fig.update_layout(xaxis_title="", yaxis_title="Revenue")
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(style_kpis(mix), use_container_width=True)

    with right:
        st.subheader("Mix Commentary (quick checks)")
        st.write(
            "- Use the date range at the top to focus on a period.\n"
            "- Compare revenue vs margin%: high revenue but low margin can be a red flag.\n"
            "- Next (Postgres): enable store/country filters on the monthly trend by generating monthly-by-store."
        )


def render_rankings_section(
    stores: pd.DataFrame, products: pd.DataFrame, customers: pd.DataFrame
) -> None:
    st.subheader("Rankings")

    # --- Store filters (based on fields present in kpi_store.csv) ---
    store_df = stores.copy()
    if not store_df.empty and "Country" in store_df.columns:
        countries = sorted([c for c in store_df["Country"].dropna().unique()])
        chosen_country = st.selectbox("Filter Stores by Country", ["(All)"] + countries)
        if chosen_country != "(All)":
            store_df = store_df[store_df["Country"] == chosen_country].copy()
    else:
        chosen_country = "(All)"

    a, b = st.columns(2)

    with a:
        st.markdown("**Top Stores (Top 20)**")
        top_stores = (
            store_df.sort_values("revenue", ascending=False).head(20).copy()
            if not store_df.empty
            else store_df
        )
        if top_stores.empty:
            st.info("No store table found yet.")
        else:
            st.dataframe(style_kpis(top_stores), use_container_width=True)

    with b:
        st.markdown("**Top Products (Top 20)**")
        top_products = (
            products.sort_values("revenue", ascending=False).head(20).copy()
            if not products.empty
            else products
        )
        if top_products.empty:
            st.info("No product table found yet.")
        else:
            st.dataframe(style_kpis(top_products), use_container_width=True)

    st.markdown("**Customer Concentration (Top 50)**")
    if customers.empty:
        st.info("No customer table found yet.")
        return

    cust = customers.copy()
    if "rev_share" not in cust.columns and "revenue" in cust.columns:
        total = cust["revenue"].sum()
        if total and total > 0:
            cust["rev_share"] = cust["revenue"] / total

    st.dataframe(style_kpis(cust.head(50)), use_container_width=True)

    if chosen_country != "(All)":
        st.caption(f"Store ranking filtered to Country = {chosen_country}")


def render_exceptions_section(exceptions: pd.DataFrame) -> None:
    if exceptions.empty:
        return

    st.subheader("Exceptions: Negative Margin (Sample)")
    st.dataframe(exceptions.head(200), use_container_width=True)
