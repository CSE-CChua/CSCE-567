import os
import pandas as pd


def clean_gpu_dataset(input_path: str, output_path: str) -> None:
    """Clean the downloaded Kaggle GPU performance dataset (train.csv)."""
    df = pd.read_csv(input_path)
    initial_rows, initial_cols = df.shape

    # Drop columns that are completely or almost completely empty
    sparse_cols = [
        "int8_performance",
        "multi_gpu",
        "bf16_performance",
        "tf32_performance",
    ]
    df = df.drop(columns=[col for col in sparse_cols if col in df.columns])

    # Remove exact duplicate rows
    df = df.drop_duplicates()

    # Drop rows missing essential performance/compute fields or with zero GPI
    df = df.dropna(subset=["cores", "fp32_performance", "gpi_value"]).copy()
    df = df[df["gpi_value"] > 0].copy()

    # Standardize RAM units: values >= 256 represent legacy MB entries -> convert to GB
    df["ram_gb"] = df["ram"].apply(lambda x: round(x / 1024.0, 2) if x >= 256 else x)
    df = df.drop(columns=["ram"])

    # Cap extreme FP64 outlier (e.g., 1,166,000.0 vs 99th percentile ~2.01)
    fp64_cap = df["fp64_performance"].quantile(0.99)
    df["fp64_performance"] = df["fp64_performance"].clip(upper=fp64_cap)

    #  Handle missing values
    # Older GPUs without RT/Tensor cores legitimately have 0
    for col in ["tensor_cores", "rt_cores"]:
        if col in df.columns:
            df[col] = df[col].fillna(0)

    # Fill remaining continuous hardware specs with column medians
    median_cols = [
        "sm_count",
        "base_clock",
        "boost_clock",
        "fp16_performance",
        "fp64_performance",
        "api_cuda",
    ]
    for col in median_cols:
        if col in df.columns:
            df[col] = df[col].fillna(df[col].median())

    # Add a performance tier column to help group/merge with Dataset 2
    df["perf_tier"] = pd.qcut(
        df["gpi_value"],
        q=4,
        labels=["Entry", "Mid-Range", "High-End", "Flagship"],
    )

    # Save cleaned dataset
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    df.to_csv(output_path, index=False)

    # Summary printout for your process document
    print("Cleaning complete.")
    print(f"Original shape: {initial_rows} rows x {initial_cols} columns")
    print(f"Cleaned shape:  {df.shape[0]} rows x {df.shape[1]} columns")
    print(f"Remaining nulls: {int(df.isnull().sum().sum())}")
    print(f"Saved to: {output_path}")


if __name__ == "__main__":
    clean_gpu_dataset(
        input_path="data/raw/train.csv",
        output_path="data/cleaned/train_cleaned.csv",
    )