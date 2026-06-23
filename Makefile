PYTHON ?= python3
ROWS ?= 100000

.PHONY: help install generate workflow validate demo clean

help:
	@echo "Available targets:"
	@echo "  help      Show this help message"
	@echo "  install   Install Python dependencies"
	@echo "  generate  Generate sample parquet data"
	@echo "  workflow  Run the parquet-to-blosc2 workflow"
	@echo "  validate  Validate the roundtrip output"
	@echo "  demo      Run generate, workflow, and validate"
	@echo "  clean     Remove generated local outputs"

install:
	$(PYTHON) -m pip install -r requirements.txt

generate:
	$(PYTHON) scripts/generate_sample_parquet.py --rows $(ROWS) --output data/sample_transactions.parquet

workflow:
	$(PYTHON) scripts/run_workflow.py --overwrite

validate:
	$(PYTHON) scripts/validate_roundtrip.py

demo: generate workflow validate

clean:
	rm -rf data/sample_transactions.parquet \
		results/sample_transactions.b2z \
		results/sample_transactions.b2d \
		results/sample_transactions_no_summary.b2z \
		results/sample_transactions_roundtrip.parquet \
		results/benchmark_summary.csv
