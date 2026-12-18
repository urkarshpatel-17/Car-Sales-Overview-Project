from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

st.set_page_config(
    page_title="Car Sales Overview Dashboard",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded",
)

DEFAULT_EXCEL_PATH = Path(__file__).parent / "car_sales.xlsx"

NUMERIC_COLUMNS = [
    "Sales_in_thousands",
    "__year_resale_value",
    "Price_in_thousands",
    "Engine_size",
    "Horsepower",
    "Wheelbase",
    "Width",
    "Length",
    "Curb_weight",
    "Fuel_capacity",
    "Fuel_efficiency",
    "Power_perf_factor",
]

PALETTE = {
    "Passenger": "#2563EB",
    "SUV": "#F97316",
}


def inject_custom_css() -> None:
    """Apply clean card styling and layout spacing."""
    st.markdown(
        """
        <style>
            .block-container {
                padding-top: 1.5rem;
                padding-bottom: 2rem;
            }
            [data-testid="stMetric"] {
                background-color: rgba(148, 163, 184, 0.08);
                border: 1px solid rgba(148, 163, 184, 0.22);
                border-radius: 12px;
                padding: 1rem 1.15rem;
            }
            [data-testid="stMetricLabel"] {
                font-size: 0.88rem;
                font-weight: 600;
            }
            [data-testid="stMetricValue"] {
                font-size: clamp(1.25rem, 1.55vw, 1.75rem);
                font-weight: 700;
            }
            .section-caption {
                color: #64748b;
                font-size: 0.88rem;
                margin-top: -0.5rem;
                margin-bottom: 0.75rem;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data
def load_dataset(file_source: str | bytes, is_csv: bool = False) -> pd.DataFrame:
    """Load and normalize the car sales Excel or CSV dataset."""
    if isinstance(file_source, bytes):
        buffer = BytesIO(file_source)
        df = pd.read_csv(buffer) if is_csv else pd.read_excel(buffer, engine="openpyxl")
    else:
        path = Path(file_source)
        df = pd.read_csv(path) if path.suffix.lower() == ".csv" else pd.read_excel(path, engine="openpyxl")

    df.columns = [str(col).strip() for col in df.columns]

    for col in NUMERIC_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if "Latest_Launch" in df.columns:
        df["Latest_Launch_Date"] = pd.to_datetime(df["Latest_Launch"], errors="coerce")

    if "Vehicle_type" in df.columns:
        # In this dataset, "Car" represents SUVs, trucks, and vans vs "Passenger" cars.
        df["Vehicle_Category"] = (
            df["Vehicle_type"]
            .astype(str)
            .str.strip()
            .replace({"Car": "SUV", "Passenger": "Passenger"})
        )
    else:
        df["Vehicle_Category"] = "Unknown"

    if "Manufacturer" in df.columns and "Model" in df.columns:
        df["Full_Name"] = df["Manufacturer"].astype(str).str.strip() + " " + df["Model"].astype(str).str.strip()

    return df


def to_excel_bytes(df: pd.DataFrame) -> bytes:
    """Serialize a DataFrame to an in-memory Excel workbook."""
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Car_Sales")
    return output.getvalue()


def main() -> None:
    inject_custom_css()

    st.title("🚗 Car Sales Overview")
    st.markdown(
        '<p class="section-caption">Interactive analytics built from the car sales Excel dataset '
        '(<code>car_sales.xlsx</code>).</p>',
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.header("Dataset & Filters")
        uploaded_file = st.file_uploader(
            "Upload custom Excel / CSV (optional)",
            type=["xlsx", "xls", "csv"],
            help="Leave empty to use the bundled car_sales.xlsx file.",
        )

        if uploaded_file is not None:
            is_csv = uploaded_file.name.lower().endswith(".csv")
            df = load_dataset(uploaded_file.getvalue(), is_csv=is_csv)
            st.success(f"Loaded `{uploaded_file.name}` ({len(df)} rows)")
        else:
            if not DEFAULT_EXCEL_PATH.exists():
                st.error(f"Dataset file not found at `{DEFAULT_EXCEL_PATH}`.")
                st.stop()
            df = load_dataset(str(DEFAULT_EXCEL_PATH))
            st.info(f"Using `{DEFAULT_EXCEL_PATH.name}` ({len(df)} rows)")

        st.divider()

        manufacturers = sorted(df["Manufacturer"].dropna().unique().tolist())
        selected_manufacturers = st.multiselect(
            "Manufacturer",
            options=manufacturers,
            default=manufacturers,
        )

        categories = sorted(df["Vehicle_Category"].dropna().unique().tolist())
        selected_categories = st.multiselect(
            "Vehicle Type (Passenger vs SUV)",
            options=categories,
            default=categories,
        )

        valid_prices = df["Price_in_thousands"].dropna()
        min_price, max_price = float(valid_prices.min()), float(valid_prices.max())
        price_range = st.slider(
            "Price Range ($ in thousands)",
            min_value=min_price,
            max_value=max_price,
            value=(min_price, max_price),
            step=0.5,
        )
        include_missing_price = st.checkbox("Include models with missing price", value=True)

        valid_hp = df["Horsepower"].dropna()
        min_hp, max_hp = int(valid_hp.min()), int(valid_hp.max())
        hp_range = st.slider(
            "Horsepower Range (HP)",
            min_value=min_hp,
            max_value=max_hp,
            value=(min_hp, max_hp),
            step=5,
        )
        include_missing_hp = st.checkbox("Include models with missing horsepower", value=True)

    price_mask = df["Price_in_thousands"].between(price_range[0], price_range[1])
    if include_missing_price:
        price_mask = price_mask | df["Price_in_thousands"].isna()

    hp_mask = df["Horsepower"].between(hp_range[0], hp_range[1])
    if include_missing_hp:
        hp_mask = hp_mask | df["Horsepower"].isna()

    filtered_df = df[
        df["Manufacturer"].isin(selected_manufacturers)
        & df["Vehicle_Category"].isin(selected_categories)
        & price_mask
        & hp_mask
    ].copy()

    if filtered_df.empty:
        st.warning("No vehicles match the selected filters. Adjust your sidebar selections to view results.")
        st.stop()

    # --- Key Overview Metrics ---
    total_models = len(filtered_df)
    unique_brands = filtered_df["Manufacturer"].nunique()
    total_sales_k = filtered_df["Sales_in_thousands"].sum()
    avg_price_k = filtered_df["Price_in_thousands"].mean()
    avg_hp = filtered_df["Horsepower"].mean()

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric(
            label="Total Car Models",
            value=f"{total_models:,}",
            delta=f"{unique_brands} manufacturers",
            delta_color="off",
        )
    with col2:
        st.metric(
            label="Total Sales",
            value=f"{total_sales_k:,.2f}K",
            delta=f"{total_sales_k * 1000:,.0f} vehicles",
            delta_color="off",
        )
    with col3:
        price_display = f"${avg_price_k:,.2f}K" if pd.notna(avg_price_k) else "N/A"
        price_sub = f"${avg_price_k * 1000:,.0f} avg MSRP" if pd.notna(avg_price_k) else "No price data"
        st.metric(
            label="Average Car Price",
            value=price_display,
            delta=price_sub,
            delta_color="off",
        )
    with col4:
        hp_display = f"{avg_hp:,.1f} HP" if pd.notna(avg_hp) else "N/A"
        max_hp_val = filtered_df["Horsepower"].max()
        hp_sub = f"Peak: {max_hp_val:,.0f} HP" if pd.notna(max_hp_val) else "No HP data"
        st.metric(
            label="Average Horsepower",
            value=hp_display,
            delta=hp_sub,
            delta_color="off",
        )

    st.divider()

    # --- Passenger vs SUV Distribution Section ---
    st.subheader("Passenger vs SUV Distribution")
    st.markdown(
        '<p class="section-caption">Note: In the source Excel dataset, <code>Vehicle_type = "Car"</code> '
        'represents SUVs, pickups, and vans, shown here as <strong>SUV</strong> alongside '
        '<strong>Passenger</strong> vehicles.</p>',
        unsafe_allow_html=True,
    )

    dist_df = (
        filtered_df.groupby("Vehicle_Category", as_index=False)
        .agg(
            Model_Count=("Model", "count"),
            Total_Sales_K=("Sales_in_thousands", "sum"),
            Avg_Price_K=("Price_in_thousands", "mean"),
            Avg_Horsepower=("Horsepower", "mean"),
        )
    )

    d_col1, d_col2 = st.columns(2)

    with d_col1:
        fig_models_pie = px.pie(
            dist_df,
            names="Vehicle_Category",
            values="Model_Count",
            hole=0.52,
            color="Vehicle_Category",
            color_discrete_map=PALETTE,
            title="Model Count Share",
        )
        fig_models_pie.update_traces(
            textposition="inside",
            textinfo="label+percent+value",
            hovertemplate="<b>%{label}</b><br>Models: %{value}<br>Share: %{percent}<extra></extra>",
        )
        fig_models_pie.update_layout(showlegend=True, margin=dict(t=45, b=10, l=10, r=10), height=320)
        st.plotly_chart(fig_models_pie, width="stretch")

    with d_col2:
        fig_sales_pie = px.pie(
            dist_df,
            names="Vehicle_Category",
            values="Total_Sales_K",
            hole=0.52,
            color="Vehicle_Category",
            color_discrete_map=PALETTE,
            title="Total Sales Volume Share (in thousands)",
        )
        fig_sales_pie.update_traces(
            textposition="inside",
            textinfo="label+percent",
            hovertemplate="<b>%{label}</b><br>Sales: %{value:,.2f}K<br>Share: %{percent}<extra></extra>",
        )
        fig_sales_pie.update_layout(showlegend=True, margin=dict(t=45, b=10, l=10, r=10), height=320)
        st.plotly_chart(fig_sales_pie, width="stretch")

    s_row_col1, s_row_col2 = st.columns([1.15, 1.25])

    with s_row_col1:
        st.markdown("**Segment Breakdown Summary**")
        summary_display = dist_df.rename(
            columns={
                "Vehicle_Category": "Type",
                "Model_Count": "Models",
                "Total_Sales_K": "Sales (K)",
                "Avg_Price_K": "Avg Price ($K)",
                "Avg_Horsepower": "Avg HP",
            }
        )
        st.dataframe(
            summary_display.style.format(
                {
                    "Models": "{:,}",
                    "Sales (K)": "{:,.2f}",
                    "Avg Price ($K)": "${:,.2f}",
                    "Avg HP": "{:,.1f}",
                }
            ),
            width="stretch",
            hide_index=True,
        )

    with s_row_col2:
        bar_colors = [PALETTE.get(cat, "#64748b") for cat in dist_df["Vehicle_Category"]]
        fig_compare = make_subplots(
            rows=1,
            cols=2,
            subplot_titles=("Avg Price ($K)", "Avg Horsepower (HP)"),
            horizontal_spacing=0.18,
        )
        fig_compare.add_trace(
            go.Bar(
                x=dist_df["Vehicle_Category"],
                y=dist_df["Avg_Price_K"],
                marker_color=bar_colors,
                text=[f"${v:.1f}K" for v in dist_df["Avg_Price_K"]],
                textposition="outside",
                showlegend=False,
            ),
            row=1,
            col=1,
        )
        fig_compare.add_trace(
            go.Bar(
                x=dist_df["Vehicle_Category"],
                y=dist_df["Avg_Horsepower"],
                marker_color=bar_colors,
                text=[f"{v:.1f}" for v in dist_df["Avg_Horsepower"]],
                textposition="outside",
                showlegend=False,
            ),
            row=1,
            col=2,
        )
        max_seg_price = dist_df["Avg_Price_K"].max()
        if pd.notna(max_seg_price) and max_seg_price > 0:
            fig_compare.update_yaxes(
                rangemode="tozero",
                range=[0, float(max_seg_price) * 1.25],
                row=1,
                col=1,
            )
        max_seg_hp = dist_df["Avg_Horsepower"].max()
        if pd.notna(max_seg_hp) and max_seg_hp > 0:
            fig_compare.update_yaxes(
                rangemode="tozero",
                range=[0, float(max_seg_hp) * 1.25],
                row=1,
                col=2,
            )
        fig_compare.update_layout(
            title="Avg Price vs Avg Horsepower by Segment",
            height=270,
            margin=dict(t=55, b=15, l=15, r=15),
        )
        st.plotly_chart(fig_compare, width="stretch")

    st.divider()

    # --- Deep-Dive Tabs ---
    tab_brands, tab_specs, tab_data = st.tabs(
        ["🏆 Top Manufacturers & Models", "⚙️ Price vs Performance", "📋 Dataset Explorer"]
    )

    with tab_brands:
        b_col1, b_col2 = st.columns(2)
        with b_col1:
            mfg_sales = (
                filtered_df.groupby(["Manufacturer", "Vehicle_Category"], as_index=False)["Sales_in_thousands"]
                .sum()
            )
            top_mfgs = (
                mfg_sales.groupby("Manufacturer")["Sales_in_thousands"]
                .sum()
                .nlargest(12)
                .index
            )
            mfg_sales_top = mfg_sales[mfg_sales["Manufacturer"].isin(top_mfgs)]
            fig_mfg = px.bar(
                mfg_sales_top,
                x="Sales_in_thousands",
                y="Manufacturer",
                color="Vehicle_Category",
                color_discrete_map=PALETTE,
                orientation="h",
                title="Top Manufacturers by Total Sales (in thousands)",
                labels={"Sales_in_thousands": "Sales (K)", "Vehicle_Category": "Type"},
            )
            fig_mfg.update_layout(
                yaxis={"categoryorder": "total ascending"},
                height=420,
                margin=dict(t=45, b=20, l=10, r=10),
            )
            st.plotly_chart(fig_mfg, width="stretch")

        with b_col2:
            top_models = filtered_df.nlargest(12, "Sales_in_thousands").sort_values("Sales_in_thousands")
            fig_models = px.bar(
                top_models,
                x="Sales_in_thousands",
                y="Full_Name",
                color="Vehicle_Category",
                color_discrete_map=PALETTE,
                orientation="h",
                title="Top 12 Best-Selling Car Models",
                labels={
                    "Sales_in_thousands": "Sales (K)",
                    "Full_Name": "Model",
                    "Vehicle_Category": "Type",
                },
                hover_data=["Price_in_thousands", "Horsepower"],
            )
            fig_models.update_layout(height=420, margin=dict(t=45, b=20, l=10, r=10))
            st.plotly_chart(fig_models, width="stretch")

    with tab_specs:
        s_col1, s_col2 = st.columns(2)
        with s_col1:
            scatter_df = filtered_df.dropna(subset=["Price_in_thousands", "Horsepower", "Sales_in_thousands"])
            fig_scatter = px.scatter(
                scatter_df,
                x="Horsepower",
                y="Price_in_thousands",
                size="Sales_in_thousands",
                color="Vehicle_Category",
                color_discrete_map=PALETTE,
                hover_name="Full_Name",
                hover_data={
                    "Sales_in_thousands": ":.2f",
                    "Engine_size": True,
                    "Fuel_efficiency": True,
                },
                title="Price vs Horsepower (Bubble Size = Sales)",
                labels={
                    "Horsepower": "Horsepower (HP)",
                    "Price_in_thousands": "Price ($K)",
                    "Vehicle_Category": "Type",
                },
            )
            fig_scatter.update_layout(height=420, margin=dict(t=45, b=20, l=10, r=10))
            st.plotly_chart(fig_scatter, width="stretch")

        with s_col2:
            eff_df = filtered_df.dropna(subset=["Engine_size", "Fuel_efficiency"])
            fig_eff = px.scatter(
                eff_df,
                x="Engine_size",
                y="Fuel_efficiency",
                color="Vehicle_Category",
                color_discrete_map=PALETTE,
                hover_name="Full_Name",
                hover_data=["Price_in_thousands", "Horsepower"],
                title="Fuel Efficiency (MPG) vs Engine Size (L)",
                labels={
                    "Engine_size": "Engine Size (L)",
                    "Fuel_efficiency": "Fuel Efficiency (MPG)",
                    "Vehicle_Category": "Type",
                },
            )
            fig_eff.update_layout(height=420, margin=dict(t=45, b=20, l=10, r=10))
            st.plotly_chart(fig_eff, width="stretch")

    with tab_data:
        search_query = st.text_input("Search by Manufacturer or Model", placeholder="e.g. Toyota, Civic, Mustang")
        display_df = filtered_df.drop(columns=["Full_Name", "Latest_Launch_Date"], errors="ignore")
        if search_query.strip():
            mask = (
                display_df["Manufacturer"].astype(str).str.contains(search_query, case=False, na=False)
                | display_df["Model"].astype(str).str.contains(search_query, case=False, na=False)
            )
            display_df = display_df[mask]

        st.dataframe(display_df, width="stretch", hide_index=True)

        dl_col1, dl_col2, _ = st.columns([1, 1, 3])
        with dl_col1:
            st.download_button(
                label="Download Filtered Excel (.xlsx)",
                data=to_excel_bytes(display_df),
                file_name="filtered_car_sales.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        with dl_col2:
            st.download_button(
                label="Download Filtered CSV",
                data=display_df.to_csv(index=False).encode("utf-8"),
                file_name="filtered_car_sales.csv",
                mime="text/csv",
            )


if __name__ == "__main__":
    main()
