# Parquet to Blosc2 Workflow Demo

A small reproducible data-engineering demo exploring the `parquet-to-blosc2` workflow from the perspective of a data analyst expanding into data engineering techniques.

## Goal

This project tests a practical workflow:

1. Generate a synthetic analytical dataset as Parquet.
2. Convert Parquet into Blosc2 formats using the `parquet-to-blosc2` CLI.
3. Compare file sizes and conversion timings.
4. Export back to Parquet.
5. Validate round-trip correctness.

## Status

Work in progress.

## Why this project exists

This demo was inspired by a documentation contribution to the `python-blosc2` project around the Parquet-to-Blosc2 workflow. The goal is not to prove that one format is universally better, but to understand where compressed, chunked storage can fit into practical analytical and data-engineering workflows.

## Planned structure

```text

scripts/
  generate_sample_parquet.py
  run_workflow.py
  validate_roundtrip.py
notebooks/
  01_parquet_to_blosc2_workflow.ipynb
results/
  benchmark_summary.csv
docs/
  learning_summary.md
```

## Notes

Generated datasets and Blosc2 output files are intentionally excluded from GitHub. They can be regenerated locally.