import os
import re
from io import StringIO
import pandas as pd
import requests


URLS = {
    "NVIDIA": "https://en.wikipedia.org/wiki/List_of_Nvidia_graphics_processing_units",
    "AMD": "https://en.wikipedia.org/wiki/List_of_AMD_graphics_processing_units",
}

HEADERS = {
    "User-Agent": "CSCE567-Student-Project/1.0 (Educational Data Visualization)"
}


def flatten_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Flatten multi-index Wikipedia table headers into single lowercase strings."""
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [
            " ".join(str(level) for level in col if "Unnamed" not in str(level)).strip()
            for col in df.columns
        ]
    else:
        df.columns = [str(c).strip() for c in df.columns]
    return df


def extract_first_number(val):
    """Extract the first numeric value from a messy string cell."""
    if pd.isna(val):
        return None
    text = str(val).replace(",", "")
    match = re.search(r"(\d+(?:\.\d+)?)", text)
    return float(match.group(1)) if match else None

def extract_price_usd(val):
    """Extract the USD dollar amount (preferring numbers after a $ sign)."""
    if pd.isna(val):
        return None
    text = str(val).replace(",", "")
    dollar_match = re.search(r"\$\s*(\d+(?:\.\d+)?)", text)
    if dollar_match:
        return float(dollar_match.group(1))
    return extract_first_number(text)

def scrape_gpu_tables(output_path: str) -> None:
    """Scrape desktop GPU specs and launch MSRPs from Wikipedia."""
    records = []

    for brand, url in URLS.items():
        print(f"Fetching {brand} tables...")
        resp = requests.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()

        tables = pd.read_html(StringIO(resp.text))
        for tbl in tables:
            tbl = flatten_columns(tbl)
            cols_lower = {c.lower(): c for c in tbl.columns}

            # Look for tables that have a model name and a launch price (MSRP)
            model_col = next((orig for low, orig in cols_lower.items() if "model" in low), None)
            price_col = next(
                (orig for low, orig in cols_lower.items() if "price" in low or "msrp" in low),
                None,
            )
            mem_col = next(
                (
                    orig
                    for low, orig in cols_lower.items()
                    if "size" in low
                    and "die" not in low
                    and "bandwidth" not in low
                    and "/s" not in low
                ),
                None,
            )
            bus_col = next(
                (orig for low, orig in cols_lower.items() if "bus width" in low),
                None,
            )
            launch_col = next((orig for low, orig in cols_lower.items() if "launch" in low and "price" not in low), None)

            if not model_col or not price_col:
                continue

            for _, row in tbl.iterrows():
                model_name = str(row[model_col]).strip()
                price_usd = extract_price_usd(row[price_col])

                # Keep only rows with a valid USD price in consumer GPU range
                if not model_name or model_name.lower() == "nan" or price_usd is None:
                    continue
                if price_usd < 50 or price_usd > 4000:
                    continue

                records.append(
                    {
                        "brand": brand,
                        "model_name": re.sub(r"\[.*?\]", "", model_name).strip(),
                        "msrp_usd": price_usd,
                        "ram_gb": extract_first_number(row[mem_col]) if mem_col else None,
                        "bus_width": extract_first_number(row[bus_col]) if bus_col else None,
                        "launch_date": re.sub(r"\[.*?\]", "", str(row[launch_col])).strip() if launch_col else None,
                        "snapshot_date": "2026-12-01",
                    }
                )

    scraped_df = pd.DataFrame(records).drop_duplicates(subset=["brand", "model_name"])
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    scraped_df.to_csv(output_path, index=False)

    print("Scraping complete.")
    print(f"Scraped shape: {scraped_df.shape[0]} rows x {scraped_df.shape[1]} columns")
    print(f"Saved to: {output_path}")
    print(scraped_df["brand"].value_counts())


if __name__ == "__main__":
    scrape_gpu_tables("data/raw/scraped_gpus_raw.csv")