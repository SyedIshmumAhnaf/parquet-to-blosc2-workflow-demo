"""
Validate that the parquet-to-blosc2 round-trip Parquet export matches the
original sample transaction dataset.
"""

from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import argparse
import sys
import numpy as np
import pandas as pd

NUMERIC_RTOL = 1e-6
NUMERIC_ATOL = 1e-8
AGGREGATE_COLUMNS = ("quantity", "revenue")

@dataclass
class CheckResult:
    """Store one validation check result for report output."""
    name: str
    passed: bool
    detail: str

def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Validate the sample Parquet round-trip export."
    )
    parser.add_argument(
        "--original",
        type=Path,
        default=Path("data/sample_transactions.parquet"),
        help="Original sample Parquet path. Default: data/sample_transactions.parquet.",
    )
    parser.add_argument(
        "--roundtrip",
        type=Path,
        default=Path("results/sample_transactions_roundtrip.parquet"),
        help=(
            "Round-trip Parquet path. "
            "Default: results/sample_transactions_roundtrip.parquet."
        ),
    )
    parser.add_argument(
        "--sample-rows",
        type=int,
        default=10,
        help="Maximum mismatch examples to include in details. Default: 10.",
    )
    return parser.parse_args()

def load_parquet(path: Path) -> pd.DataFrame:
    """Read a Parquet file into a DataFrame."""
    return pd.read_parquet(path)

def dtype_family(series: pd.Series) -> str:
    """Return a broad dtype family used for compatibility checks."""
    dtype = series.dtype
    if pd.api.types.is_datetime64_any_dtype(dtype):
        return "timestamp"
    if pd.api.types.is_bool_dtype(dtype):
        return "bool"
    if pd.api.types.is_numeric_dtype(dtype):
        return "numeric"
    if (
        isinstance(dtype, pd.CategoricalDtype)
        or pd.api.types.is_string_dtype(dtype)
        or pd.api.types.is_object_dtype(dtype)
    ):
        return "string_like"
    return str(dtype)

def sample_list(values: list[str], sample_rows: int) -> str:
    """Return a short comma-separated sample list."""
    if sample_rows <= 0:
        return ""
    return ", ".join(values[:sample_rows])

def compare_columns(
    original: pd.DataFrame,
    roundtrip: pd.DataFrame,
    sample_rows: int,
) -> CheckResult:
    """Validate column count, names, order, and broad dtype compatibility."""
    if len(original.columns) != len(roundtrip.columns):
        return CheckResult(
            "Column check",
            False,
            f"column count differs: {len(original.columns)} != {len(roundtrip.columns)}",
        )

    original_columns = list(original.columns)
    roundtrip_columns = list(roundtrip.columns)
    if original_columns != roundtrip_columns:
        mismatches = [
            f"{idx}: {left!r} != {right!r}"
            for idx, (left, right) in enumerate(zip(original_columns, roundtrip_columns))
            if left != right
        ]
        detail = sample_list(mismatches, sample_rows) or "column names/order differs"
        return CheckResult("Column check", False, detail)

    incompatible = []
    for column in original_columns:
        left_family = dtype_family(original[column])
        right_family = dtype_family(roundtrip[column])
        if left_family != right_family:
            incompatible.append(
                f"{column}: {original[column].dtype} != {roundtrip[column].dtype}"
            )

    if incompatible:
        detail = sample_list(incompatible, sample_rows)
        return CheckResult("Column check", False, f"incompatible dtypes: {detail}")

    return CheckResult(
        "Column check",
        True,
        "same names/order with compatible dtype families",
    )

def compare_numeric_columns(
    original: pd.DataFrame,
    roundtrip: pd.DataFrame,
    sample_rows: int,
) -> CheckResult:
    """Validate numeric columns within a small floating-point tolerance."""
    if len(original) != len(roundtrip):
        return CheckResult(
            "Numeric check",
            False,
            "row count differs; value comparison skipped",
        )

    numeric_columns = [
        column
        for column in original.columns
        if dtype_family(original[column]) == "numeric"
        and column in roundtrip
        and dtype_family(roundtrip[column]) == "numeric"
    ]
    if not numeric_columns:
        return CheckResult("Numeric check", True, "no numeric columns")

    mismatches = []
    for column in numeric_columns:
        left = original[column].to_numpy(dtype=np.float64, na_value=np.nan)
        right = roundtrip[column].to_numpy(dtype=np.float64, na_value=np.nan)
        matches = np.isclose(
            left,
            right,
            rtol=NUMERIC_RTOL,
            atol=NUMERIC_ATOL,
            equal_nan=True,
        )
        if not bool(np.all(matches)):
            mismatch_count = int(np.size(matches) - np.count_nonzero(matches))
            mismatches.append(f"{column}: {mismatch_count} mismatched values")

    if mismatches:
        return CheckResult(
            "Numeric check",
            False,
            sample_list(mismatches, sample_rows),
        )

    return CheckResult(
        "Numeric check",
        True,
        f"{len(numeric_columns)} columns match within tolerance",
    )


def compare_timestamp_columns(
    original: pd.DataFrame,
    roundtrip: pd.DataFrame,
    sample_rows: int,
) -> CheckResult:
    """Validate timestamp columns by exact timestamp values."""
    if len(original) != len(roundtrip):
        return CheckResult(
            "Timestamp check",
            False,
            "row count differs; value comparison skipped",
        )

    timestamp_columns = [
        column
        for column in original.columns
        if dtype_family(original[column]) == "timestamp"
        and column in roundtrip
        and dtype_family(roundtrip[column]) == "timestamp"
    ]
    if not timestamp_columns:
        return CheckResult("Timestamp check", True, "no timestamp columns")

    mismatches = []
    for column in timestamp_columns:
        left = pd.to_datetime(original[column])
        right = pd.to_datetime(roundtrip[column])
        matches = (left == right) | (left.isna() & right.isna())
        if not bool(matches.all()):
            mismatch_count = int((~matches).sum())
            mismatches.append(f"{column}: {mismatch_count} mismatched values")

    if mismatches:
        return CheckResult(
            "Timestamp check",
            False,
            sample_list(mismatches, sample_rows),
        )

    return CheckResult(
        "Timestamp check",
        True,
        f"{len(timestamp_columns)} columns match exactly",
    )


def compare_string_like_columns(
    original: pd.DataFrame,
    roundtrip: pd.DataFrame,
    sample_rows: int,
) -> CheckResult:
    """Validate string and categorical columns by their string values."""
    if len(original) != len(roundtrip):
        return CheckResult(
            "String/category check",
            False,
            "row count differs; value comparison skipped",
        )

    string_columns = [
        column
        for column in original.columns
        if dtype_family(original[column]) == "string_like"
        and column in roundtrip
        and dtype_family(roundtrip[column]) == "string_like"
    ]
    if not string_columns:
        return CheckResult("String/category check", True, "no string-like columns")

    mismatches = []
    for column in string_columns:
        left = original[column].astype("string")
        right = roundtrip[column].astype("string")
        matches = (left == right) | (left.isna() & right.isna())
        matches = matches.fillna(False)
        if not bool(matches.all()):
            mismatch_count = int((~matches).sum())
            mismatches.append(f"{column}: {mismatch_count} mismatched values")

    if mismatches:
        return CheckResult(
            "String/category check",
            False,
            sample_list(mismatches, sample_rows),
        )

    return CheckResult(
        "String/category check",
        True,
        f"{len(string_columns)} columns match by string value",
    )

def compare_aggregates(
    original: pd.DataFrame,
    roundtrip: pd.DataFrame,
    sample_rows: int,
) -> CheckResult:
    """Validate aggregate totals for quantity and revenue."""
    missing = [
        column
        for column in AGGREGATE_COLUMNS
        if column not in original.columns or column not in roundtrip.columns
    ]
    if missing:
        return CheckResult(
            "Aggregate check",
            False,
            f"missing aggregate columns: {sample_list(missing, sample_rows)}",
        )

    mismatches = []
    for column in AGGREGATE_COLUMNS:
        if (
            dtype_family(original[column]) != "numeric"
            or dtype_family(roundtrip[column]) != "numeric"
        ):
            mismatches.append(f"{column}: not numeric")
            continue

        left_total = float(original[column].sum())
        right_total = float(roundtrip[column].sum())
        if not np.isclose(
            left_total,
            right_total,
            rtol=NUMERIC_RTOL,
            atol=NUMERIC_ATOL,
            equal_nan=True,
        ):
            mismatches.append(f"{column}: {left_total} != {right_total}")

    if mismatches:
        return CheckResult(
            "Aggregate check",
            False,
            sample_list(mismatches, sample_rows),
        )

    return CheckResult(
        "Aggregate check",
        True,
        "quantity and revenue totals match",
    )

def validate_input_paths(original_path: Path, roundtrip_path: Path) -> bool:
    """Check required files exist and print recovery commands when missing."""
    passed = True
    if not original_path.exists():
        print(
            f"Original Parquet file not found: {original_path}\n"
            "Generate it first with:\n"
            "  python scripts/generate_sample_parquet.py",
            file=sys.stderr,
        )
        passed = False

    if not roundtrip_path.exists():
        print(
            f"Round-trip Parquet file not found: {roundtrip_path}\n"
            "Run the workflow first with:\n"
            "  python scripts/run_workflow.py --overwrite",
            file=sys.stderr,
        )
        passed = False

    return passed

def print_report(
    original: pd.DataFrame,
    roundtrip: pd.DataFrame,
    results: list[CheckResult],
) -> None:
    """Print a concise validation report."""
    print("Validation report")
    print(f"Original shape: {original.shape}")
    print(f"Roundtrip shape: {roundtrip.shape}")
    for result in results:
        status = "PASS" if result.passed else "FAIL"
        print(f"{result.name}: {status} - {result.detail}")

    final_status = "PASS" if all(result.passed for result in results) else "FAIL"
    print(f"Final: {final_status}")

def main() -> int:
    """Validate the round-trip Parquet export and return a process status."""
    args = parse_args()

    if args.sample_rows < 0:
        print("--sample-rows must be zero or greater", file=sys.stderr)
        return 1

    if not validate_input_paths(args.original, args.roundtrip):
        return 1

    original = load_parquet(args.original)
    roundtrip = load_parquet(args.roundtrip)

    shape_result = CheckResult(
        "Shape check",
        original.shape == roundtrip.shape,
        "same row and column count"
        if original.shape == roundtrip.shape
        else f"{original.shape} != {roundtrip.shape}",
    )
    results = [
        shape_result,
        compare_columns(original, roundtrip, args.sample_rows),
        compare_numeric_columns(original, roundtrip, args.sample_rows),
        compare_timestamp_columns(original, roundtrip, args.sample_rows),
        compare_string_like_columns(original, roundtrip, args.sample_rows),
        compare_aggregates(original, roundtrip, args.sample_rows),
    ]

    print_report(original, roundtrip, results)
    return 0 if all(result.passed for result in results) else 1

if __name__ == "__main__":
    raise SystemExit(main())
