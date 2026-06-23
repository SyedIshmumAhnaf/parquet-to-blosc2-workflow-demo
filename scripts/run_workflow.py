"""
Run the parquet-to-blosc2 conversion workflow and summarize output sizes.
"""

from __future__ import annotations
from pathlib import Path
import argparse
import csv
import shlex
import subprocess
import sys
import time

BYTES_PER_MB = 1024 * 1024

def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run the parquet-to-blosc2 workflow for the sample dataset."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/sample_transactions.parquet"),
        help="Input Parquet path. Default: data/sample_transactions.parquet.",
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=Path("results"),
        help="Directory for generated workflow outputs. Default: results.",
    )
    parser.add_argument(
        "--cli",
        type=Path,
        default=Path("./.venv/bin/parquet-to-blosc2"),
        help="parquet-to-blosc2 executable. Default: ./.venv/bin/parquet-to-blosc2.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Pass --overwrite to parquet-to-blosc2 commands.",
    )
    parser.add_argument(
        "--fixed-str-maxlen",
        type=int,
        default=64,
        help="Fixed string max length for .b2d conversion. Default: 64.",
    )
    parser.add_argument(
        "--chunks",
        type=int,
        default=8192,
        help="Chunk size for .b2d conversion. Default: 8192.",
    )
    parser.add_argument(
        "--blocks",
        type=int,
        default=1024,
        help="Block size for .b2d conversion. Default: 1024.",
    )
    return parser.parse_args()

def format_command(command: list[str]) -> str:
    """Return a shell-like command string for display and CSV output."""
    return shlex.join(command)

def run_command(command: list[str]) -> dict[str, object]:
    """Run a command, capturing timing, return code, stdout, and stderr."""
    start = time.perf_counter()
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
        )
        elapsed_seconds = time.perf_counter() - start

        return {
            "command": format_command(command),
            "elapsed_seconds": elapsed_seconds,
            "returncode": completed.returncode,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
        }
    except FileNotFoundError as exc:
        elapsed_seconds = time.perf_counter() - start
        return {
            "command": format_command(command),
            "elapsed_seconds": elapsed_seconds,
            "returncode": 127,
            "stdout": "",
            "stderr": str(exc),
        }

def path_size_bytes(path: Path) -> int:
    """Return a file size, or a recursive directory size, in bytes."""
    if path.is_dir():
        return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())
    return path.stat().st_size

def write_summary_csv(summary_path: Path, rows: list[dict[str, object]]) -> None:
    """Write benchmark summary rows to CSV."""
    fieldnames = ["step", "output_path", "elapsed_seconds", "size_mb", "command"]
    with summary_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

def main() -> int:
    """Run the conversion workflow and write benchmark_summary.csv."""
    args = parse_args()

    if not args.input.exists():
        print(
            f"Input Parquet file not found: {args.input}\n"
            "Generate it first with:\n"
            "  python scripts/generate_sample_parquet.py",
            file=sys.stderr,
        )
        return 1

    args.results_dir.mkdir(parents=True, exist_ok=True)

    b2z_path = args.results_dir / "sample_transactions.b2z"
    b2d_path = args.results_dir / "sample_transactions.b2d"
    b2z_no_summary_path = args.results_dir / "sample_transactions_no_summary.b2z"
    roundtrip_path = args.results_dir / "sample_transactions_roundtrip.parquet"
    summary_path = args.results_dir / "benchmark_summary.csv"

    cli = str(args.cli)
    input_path = str(args.input)
    overwrite_args = ["--overwrite"] if args.overwrite else []

    workflow_steps = [
        {
            "step": "convert_b2z",
            "output_path": b2z_path,
            "command": [
                cli,
                *overwrite_args,
                input_path,
                str(b2z_path),
            ],
        },
        {
            "step": "convert_b2d",
            "output_path": b2d_path,
            "command": [
                cli,
                *overwrite_args,
                "--fixed-str-maxlen",
                str(args.fixed_str_maxlen),
                "--chunks",
                str(args.chunks),
                "--blocks",
                str(args.blocks),
                input_path,
                str(b2d_path),
            ],
        },
        {
            "step": "convert_b2z_no_summary",
            "output_path": b2z_no_summary_path,
            "command": [
                cli,
                *overwrite_args,
                "--no-summary-index",
                input_path,
                str(b2z_no_summary_path),
            ],
        },
        {
            "step": "export_roundtrip_parquet",
            "output_path": roundtrip_path,
            "command": [
                cli,
                "--export",
                *overwrite_args,
                str(b2z_path),
                str(roundtrip_path),
            ],
        },
    ]

    completed_steps: list[dict[str, object]] = []
    for step in workflow_steps:
        result = run_command(step["command"])
        completed_steps.append({**step, **result})

        if result["returncode"] != 0:
            print(f"Command failed: {result['command']}", file=sys.stderr)
            print(f"Return code: {result['returncode']}", file=sys.stderr)
            if result["stdout"]:
                print("\nstdout:", file=sys.stderr)
                print(result["stdout"], file=sys.stderr)
            if result["stderr"]:
                print("\nstderr:", file=sys.stderr)
                print(result["stderr"], file=sys.stderr)
            return int(result["returncode"])

    sizes_mb = {
        "input_parquet": path_size_bytes(args.input) / BYTES_PER_MB,
        "b2z": path_size_bytes(b2z_path) / BYTES_PER_MB,
        "b2d": path_size_bytes(b2d_path) / BYTES_PER_MB,
        "b2z_no_summary": path_size_bytes(b2z_no_summary_path) / BYTES_PER_MB,
        "roundtrip_parquet": path_size_bytes(roundtrip_path) / BYTES_PER_MB,
    }

    csv_rows = [
        {
            "step": "input_parquet",
            "output_path": str(args.input),
            "elapsed_seconds": "",
            "size_mb": f"{sizes_mb['input_parquet']:.4f}",
            "command": "",
        }
    ]

    output_size_keys = {
        "convert_b2z": "b2z",
        "convert_b2d": "b2d",
        "convert_b2z_no_summary": "b2z_no_summary",
        "export_roundtrip_parquet": "roundtrip_parquet",
    }
    for step in completed_steps:
        step_name = str(step["step"])
        csv_rows.append(
            {
                "step": step_name,
                "output_path": str(step["output_path"]),
                "elapsed_seconds": f"{float(step['elapsed_seconds']):.4f}",
                "size_mb": f"{sizes_mb[output_size_keys[step_name]]:.4f}",
                "command": str(step["command"]),
            }
        )

    write_summary_csv(summary_path, csv_rows)

    print(f"Benchmark summary written to {summary_path}")
    print()
    print(f"{'step':<26} {'seconds':>10} {'size_mb':>10} output")
    print("-" * 72)
    for row in csv_rows:
        seconds = row["elapsed_seconds"] or "-"
        print(
            f"{row['step']:<26} {seconds:>10} {row['size_mb']:>10} "
            f"{row['output_path']}"
        )

    return 0

if __name__ == "__main__":
    raise SystemExit(main())
