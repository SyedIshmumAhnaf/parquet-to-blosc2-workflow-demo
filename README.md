# Parquet to Blosc2 CLI Workflow Demo

## Short description

This is a small portfolio project that explores the `python-blosc2` `parquet-to-blosc2` CLI workflow from a data analyst/data engineering learning perspective.

The goal is hands-on understanding: generate a sample analytical dataset, convert it from Parquet into Blosc2 outputs, export it back to Parquet, and validate that the round trip preserves the expected data.

## Why I built this

This project was inspired by my documentation contribution to `python-blosc2` around the Parquet-to-Blosc2 workflow. I wanted a small local demo I could run end to end while learning where the CLI might fit into my own data workflow.

This is not a production benchmark and does not try to prove that Blosc2 is better than Parquet, Pandas, NumPy, Zarr, or any other tool. It is a focused learning project for testing the workflow on generated data.

## What this demo does

- Generates a synthetic transaction/event dataset as Parquet.
- Converts the Parquet file to `.b2z`, a compact file-backed Blosc2 output.
- Converts the Parquet file to `.b2d`, a directory-backed Blosc2 output, using `--fixed-str-maxlen`, `--chunks`, and `--blocks`.
- Runs a `.b2z` conversion without the summary index.
- Exports a `.b2z` file back to Parquet.
- Validates the original and round-trip Parquet files.
- Writes a small benchmark summary CSV for local inspection.

Generated data and Blosc2 outputs are intentionally ignored by Git because they can be regenerated locally.

## Repository structure

| Path | Purpose |
| --- | --- |
| `scripts/generate_sample_parquet.py` | Generates the sample transaction Parquet dataset. |
| `scripts/run_workflow.py` | Runs the `parquet-to-blosc2` conversion/export workflow and writes `results/benchmark_summary.csv`. |
| `scripts/validate_roundtrip.py` | Compares the original and exported Parquet files. |
| `Makefile` | Provides the main setup, demo, validation, and cleanup commands. |
| `requirements.txt` | Lists Python dependencies, including `blosc2[parquet]`, `pandas`, `pyarrow`, and `numpy`. |
| `data/` | Local generated Parquet data location. |
| `results/` | Local generated Blosc2 outputs, round-trip Parquet output, and benchmark summary. |

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
make install
```

## Run the demo

Run the default demo with 100,000 generated rows:

```bash
make demo
```

Override the generated row count:

```bash
make demo ROWS=1000000
```

Run validation separately:

```bash
make validate
```

## Workflow steps

The demo covers these workflow paths:

| Step | Output | Notes |
| --- | --- | --- |
| Generate sample data | `data/sample_transactions.parquet` | Synthetic transaction/event data. |
| Parquet to `.b2z` | `results/sample_transactions.b2z` | Compact file-backed Blosc2 output. |
| Parquet to `.b2d` | `results/sample_transactions.b2d` | Directory-backed output using `--fixed-str-maxlen`, `--chunks`, and `--blocks`. |
| Parquet to `.b2z` without summary index | `results/sample_transactions_no_summary.b2z` | Uses `--no-summary-index`. |
| Export back to Parquet | `results/sample_transactions_roundtrip.parquet` | Uses `--export`. |
| Round-trip validation | terminal report | Compares original and exported Parquet files. |

## Example benchmark output

These numbers come from a local run. Re-running `make demo` regenerates `results/benchmark_summary.csv` with your own environment's numbers.

| Step | Output | Seconds | Size MB |
| --- | --- | ---: | ---: |
| `input_parquet` | `data/sample_transactions.parquet` | - | 2.2560 |
| `convert_b2z` | `results/sample_transactions.b2z` | 0.3533 | 1.6895 |
| `convert_b2d` | `results/sample_transactions.b2d` | 0.3642 | 1.8226 |
| `convert_b2z_no_summary` | `results/sample_transactions_no_summary.b2z` | 0.3207 | 1.6859 |
| `export_roundtrip_parquet` | `results/sample_transactions_roundtrip.parquet` | 0.4597 | 2.0755 |

These numbers are useful for checking that the workflow ran successfully on my machine. They should not be treated as general performance claims.

## Validation checks

`make validate` compares the original Parquet file with the exported round-trip Parquet file. The validation script checks:

- row and column shape
- column names and order
- broad dtype compatibility
- numeric values within a small tolerance
- timestamp values
- string/category values
- aggregate totals for `quantity` and `revenue`

## Key observations

- The CLI workflow is straightforward to run from a Makefile once dependencies are installed.
- `.b2z` is convenient when I want a single compact file-backed output.
- `.b2d` is useful to test directory-backed output and explicit layout options such as chunks and blocks.
- The round-trip validation step is important because size and timing numbers alone do not show whether the exported data still matches expectations.
- The benchmark CSV is best read as local run evidence, not as a broad comparison between storage formats.

## Limitations

- The dataset is synthetic and small by default.
- The benchmark output comes from one local environment and one generated dataset shape.
- The workflow does not test query performance or downstream analytics behavior.
- The validation checks are practical sanity checks, not a complete data quality framework.
- The project is meant for learning the CLI workflow, not for production storage recommendations.

## Future improvements

- Add a notebook or short report that visualizes size and timing results across row counts.
- Try a few different generated schemas, including wider tables and more missing values.
- Compare behavior across multiple row counts using the same validation path.
- Add CI that runs a smaller version of the workflow.
- Document any useful lessons from testing the workflow on a real non-sensitive dataset.
