import os
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


TIER_ORDER = [
    "Entry (<$250)",
    "Mid-Range ($250-500)",
    "High-End ($500-900)",
    "Flagship ($900+)",
]

BRAND_COLORS = {
    "NVIDIA": "#76B900",
    "AMD": "#ED1C24",
}


def save_chart(fig: go.Figure, base_path: str) -> None:
    """Save a Plotly figure as both interactive HTML and static PNG."""
    fig.write_html(f"{base_path}.html")
    fig.write_image(f"{base_path}.png", width=1100, height=650, scale=2)


def generate_visualizations(input_path: str, output_dir: str) -> None:
    """Build 4 distinct visualizations from the merged GPU dataset."""
    df = pd.read_csv(input_path)
    df["budget_tier"] = pd.Categorical(
        df["budget_tier"], categories=TIER_ORDER, ordered=True
    )
    os.makedirs(output_dir, exist_ok=True)

    # Scatter Plot: Retail MSRP vs. Average GPI Performance
    fig_scatter = px.scatter(
        df,
        x="msrp_usd",
        y="avg_gpi_value",
        color="brand",
        color_discrete_map=BRAND_COLORS,
        hover_name="model_name",
        hover_data={
            "msrp_usd": ":$.0f",
            "avg_gpi_value": ":.2f",
            "gpi_per_dollar": ":.4f",
            "ram_gb": True,
            "bus_width": True,
            "launch_year": True,
        },
        labels={
            "msrp_usd": "Launch MSRP (USD)",
            "avg_gpi_value": "Average GPI Performance Score",
            "brand": "Manufacturer",
        },
        title="GPU Price vs. Performance: Diminishing Returns at Flagship Pricing",
        template="plotly_white",
    )
    fig_scatter.update_traces(marker=dict(size=10, opacity=0.85, line=dict(width=1, color="#222222")))
    save_chart(fig_scatter, os.path.join(output_dir, "01_price_vs_performance_scatter"))

    # Grouped Bar Chart: Average Cost per GPI Point by Budget Tier & Brand
    bar_df = (
        df.groupby(["budget_tier", "brand"], observed=True, as_index=False)["cost_per_gpi"]
        .mean()
        .round(2)
    )
    fig_bar = px.bar(
        bar_df,
        x="budget_tier",
        y="cost_per_gpi",
        color="brand",
        barmode="group",
        color_discrete_map=BRAND_COLORS,
        text="cost_per_gpi",
        labels={
            "budget_tier": "Budget Tier",
            "cost_per_gpi": "Average Cost per GPI Point (USD)",
            "brand": "Manufacturer",
        },
        title="Cost per Benchmark Point by Budget Tier and Manufacturer",
        template="plotly_white",
    )
    fig_bar.update_traces(texttemplate="$%{text:.2f}", textposition="outside")
    save_chart(fig_bar, os.path.join(output_dir, "02_cost_per_point_grouped_bar"))

    # Box Plot: Performance-per-Dollar Distribution Across Budget Tiers
    fig_box = px.box(
        df,
        x="budget_tier",
        y="gpi_per_dollar",
        color="budget_tier",
        category_orders={"budget_tier": TIER_ORDER},
        points="all",
        hover_name="model_name",
        labels={
            "budget_tier": "Budget Tier",
            "gpi_per_dollar": "Performance per Dollar (GPI / USD)",
        },
        title="Value Efficiency Distribution (GPI per Dollar) Across Budget Tiers",
        template="plotly_white",
    )
    fig_box.update_layout(showlegend=False)
    save_chart(fig_box, os.path.join(output_dir, "03_value_distribution_boxplot"))

    # Line Chart: Indexed Price Growth vs. Performance Growth by Budget Tier
    tier_summary = (
        df.groupby("budget_tier", observed=True, as_index=False)
        .agg(mean_price=("msrp_usd", "mean"), mean_gpi=("avg_gpi_value", "mean"))
    )
    base_price = tier_summary["mean_price"].iloc[0]
    base_gpi = tier_summary["mean_gpi"].iloc[0]
    tier_summary["Price Index (Entry = 100)"] = (tier_summary["mean_price"] / base_price) * 100
    tier_summary["Performance Index (Entry = 100)"] = (tier_summary["mean_gpi"] / base_gpi) * 100

    fig_line = go.Figure()
    fig_line.add_trace(
        go.Scatter(
            x=tier_summary["budget_tier"],
            y=tier_summary["Price Index (Entry = 100)"],
            mode="lines+markers+text",
            name="Average Price Index",
            line=dict(color="#D62728", width=3),
            marker=dict(size=9),
            text=[f"{v:.0f}%" for v in tier_summary["Price Index (Entry = 100)"]],
            textposition="top center",
        )
    )
    fig_line.add_trace(
        go.Scatter(
            x=tier_summary["budget_tier"],
            y=tier_summary["Performance Index (Entry = 100)"],
            mode="lines+markers+text",
            name="Average Performance Index",
            line=dict(color="#1F77B4", width=3),
            marker=dict(size=9),
            text=[f"{v:.0f}%" for v in tier_summary["Performance Index (Entry = 100)"]],
            textposition="bottom center",
        )
    )
    fig_line.update_layout(
        title="Diminishing Returns: Price Growth vs. Performance Growth (Entry Tier = 100%)",
        xaxis_title="Budget Tier",
        yaxis_title="Index Relative to Entry Tier (%)",
        template="plotly_white",
    )
    save_chart(fig_line, os.path.join(output_dir, "04_diminishing_returns_line"))

    print("All 4 visualizations saved to:", output_dir)


if __name__ == "__main__":
    generate_visualizations(
        input_path="data/cleaned/merged_gpus.csv",
        output_dir="visuals",
    )