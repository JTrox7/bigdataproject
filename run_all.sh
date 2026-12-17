#!/usr/bin/env bash
# runs every step in order and saves output to logs/run_all.txt
set -euo pipefail
source .venv/bin/activate
mkdir -p logs results
rm -f logs/load_results.jsonl

{
  echo "=== prepare ===";       python src/prepare.py
  echo "=== load postgres ==="; python src/load_postgres.py
  echo "=== load mongo ===";    python src/load_mongo.py
  echo "=== queries ===";       python src/run_queries.py
  echo "=== summary ===";       python src/summarize.py
} 2>&1 | tee logs/run_all.txt
