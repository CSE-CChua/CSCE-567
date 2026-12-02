import os
import re
import pandas as pd


def extract_year(val):
    """Extract a 4-digit release year from a launch_date string."""
    if pd.isna(val):
        return None
    match = re.search(r"(19|20)\d{2}", str(val))
    return int(match.group(0)) if match else None


def clean_and_merge(
    train_clean_path: str,
    scraped_raw_path: str,
    scraped_clean_path: str,
    merged_output_path: str,
) -> None:
    """Clean the scraped GPU pricing dataset and merge it with train_cleaned.csv."""
    train_df = pd.read_csv(train_clean_path)
    scraped_df = pd.read_csv(scraped_raw_path)

    # Clean the scraped dataset
    scraped_df = scraped_df.dropna(subset=["msrp_usd", "ram_gb"]).copy()
    scraped_df["ram_gb"] = scraped_df["ram_gb"].apply(
        lambda x: round(x / 1024.0, 2) if x >= 256 else float(x)
    )
    scraped_df["bus_width"] = scraped_df["bus_width"].astype(float)
    scraped_df["launch_year"] = scraped_df["launch_date"].apply(extract_year)

    # Keep modern consumer GPUs (2018+) if launch_year is available
    scraped_df = scraped_df[
        scraped_df["launch_year"].isna() | (scraped_df["launch_year"] >= 2018)
    ].copy()

    os.makedirs(os.path.dirname(scraped_clean_path), exist_ok=True)
    scraped_df.to_csv(scraped_clean_path, index=False)

    # Aggregate train_cleaned.csv by (ram_gb, bus_width) to prevent many-to-many explosion
    train_summary = (
        train_df.groupby(["ram_gb"], as_index=False)
        .agg(
            avg_gpi_value=("gpi_value", "mean"),
            median_gpi_value=("gpi_value", "median"),
            avg_fp32_tflops=("fp32_performance", "mean"),
            avg_cores=("cores", "mean"),
            avg_boost_clock=("boost_clock", "mean"),
            sample_count=("id", "count"),
        )
    )

    # Merge scraped GPUs with aggregated benchmark performance
    merged_df = pd.merge(
        scraped_df,
        train_summary,
        on=["ram_gb"],
        how="inner",
    )

    # Feature engineering for price-to-performance visualizations
    merged_df["gpi_per_dollar"] = (
        merged_df["avg_gpi_value"] / merged_df["msrp_usd"]
    ).round(4)
    merged_df["cost_per_gpi"] = (
        merged_df["msrp_usd"] / merged_df["avg_gpi_value"]
    ).round(2)

    merged_df["budget_tier"] = pd.cut(
        merged_df["msrp_usd"],
        bins=[0, 250, 500, 900, 10000],
        labels=["Entry (<$250)", "Mid-Range ($250-500)", "High-End ($500-900)", "Flagship ($900+)"],
    )

    merged_df.to_csv(merged_output_path, index=False)

    print("Merge complete.")
    print(f"Scraped cleaned shape: {scraped_df.shape[0]} rows x {scraped_df.shape[1]} columns")
    print(f"Merged dataset shape:  {merged_df.shape[0]} rows x {merged_df.shape[1]} columns")
    print(f"Saved scraped cleaned to: {scraped_clean_path}")
    print(f"Saved merged dataset to:  {merged_output_path}")


if __name__ == "__main__":
    clean_and_merge(
        train_clean_path="data/cleaned/train_cleaned.csv",
        scraped_raw_path="data/raw/scraped_gpus_raw.csv",
        scraped_clean_path="data/cleaned/scraped_gpus_cleaned.csv",
        merged_output_path="data/cleaned/merged_gpus.csv",
    )