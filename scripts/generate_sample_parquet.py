"""
This script creates sample transaction/event data for demonstrating the
python-blosc2 parquet-to-blosc2 CLI workflow in later steps.
"""

from __future__ import annotations
from pathlib import Path
import argparse
import numpy as np
import pandas as pd

SECONDS_PER_DAY = 24 * 60 * 60

def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Generate a synthetic transaction/event Parquet dataset."
    )
    parser.add_argument(
        "--rows",
        type=int,
        default=100_000,
        help="Number of rows to generate. Default: 100000.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/sample_transactions.parquet"),
        help="Output Parquet path. Default: data/sample_transactions.parquet.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducible data. Default: 42.",
    )
    parser.add_argument(
        "--start-date",
        default="2025-01-01",
        help="Inclusive start date in YYYY-MM-DD format. Default: 2025-01-01.",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=90,
        help="Number of days covered by generated timestamps. Default: 90.",
    )
    return parser.parse_args()

def generate_transactions(
    rows: int,
    seed: int,
    start_date: str,
    days: int,
) -> pd.DataFrame:
    """Generate a synthetic transaction/event DataFrame."""
    if rows <= 0:
        raise ValueError("--rows must be a positive integer")
    if days <= 0:
        raise ValueError("--days must be a positive integer")

    start_timestamp = pd.Timestamp(start_date)
    rng = np.random.default_rng(seed)

    customer_segments = np.array(
        ["consumer", "small_business", "enterprise", "public_sector"],
        dtype=object,
    )
    regions = np.array(
        ["north_america", "europe", "asia_pacific", "latin_america", "middle_east_africa"],
        dtype=object,
    )
    product_categories = np.array(
        ["hardware", "software", "services", "training", "support"],
        dtype=object,
    )

    timestamp_offsets = rng.integers(
        0,
        days * SECONDS_PER_DAY,
        size=rows,
        dtype=np.int64,
    )
    quantities = rng.integers(1, 12, size=rows, dtype=np.int16)
    unit_prices = rng.lognormal(mean=3.6, sigma=0.55, size=rows).round(2)
    discount_rates = rng.choice(
        np.array([0.0, 0.05, 0.10, 0.15, 0.20, 0.25]),
        size=rows,
        p=np.array([0.40, 0.18, 0.17, 0.13, 0.08, 0.04]),
    )
    revenue = (quantities * unit_prices * (1.0 - discount_rates)).round(2)

    return pd.DataFrame(
        {
            "transaction_id": np.arange(1, rows + 1, dtype=np.int64),
            "event_timestamp": start_timestamp
            + pd.to_timedelta(timestamp_offsets, unit="s"),
            "customer_segment": pd.Categorical(
                rng.choice(
                    customer_segments,
                    size=rows,
                    p=np.array([0.58, 0.25, 0.13, 0.04]),
                )
            ),
            "region": pd.Categorical(
                rng.choice(
                    regions,
                    size=rows,
                    p=np.array([0.38, 0.28, 0.22, 0.07, 0.05]),
                )
            ),
            "product_category": pd.Categorical(
                rng.choice(
                    product_categories,
                    size=rows,
                    p=np.array([0.30, 0.27, 0.22, 0.09, 0.12]),
                )
            ),
            "quantity": quantities,
            "unit_price": unit_prices,
            "discount_rate": discount_rates,
            "revenue": revenue,
        }
    )

def main() -> None:
    """Generate the dataset, write it to Parquet, and print a short summary."""
    args = parse_args()

    transactions = generate_transactions(
        rows=args.rows,
        seed=args.seed,
        start_date=args.start_date,
        days=args.days,
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    transactions.to_parquet(args.output, index=False)

    file_size_mb = args.output.stat().st_size / (1024 * 1024)
    min_timestamp = transactions["event_timestamp"].min()
    max_timestamp = transactions["event_timestamp"].max()

    print(f"Output: {args.output}")
    print(f"Rows: {len(transactions)}")
    print(f"Columns: {len(transactions.columns)}")
    print(f"File size: {file_size_mb:.2f} MB")
    print(f"Timestamp range: {min_timestamp} to {max_timestamp}")

if __name__ == "__main__":
    main()
