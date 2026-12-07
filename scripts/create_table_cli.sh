#!/usr/bin/env bash
# AWS CLI equivalent of the ResumeTable resource in template.yaml (manual / console-free alternative).
# Usage: scripts/create_table_cli.sh <table-name> [resume-id]   then load data with scripts/seed_table.py
set -euo pipefail
TABLE=${1:?table name}

aws dynamodb create-table --table-name "$TABLE" \
  --attribute-definitions AttributeName=pk,AttributeType=S AttributeName=sk,AttributeType=S \
  --key-schema AttributeName=pk,KeyType=HASH AttributeName=sk,KeyType=RANGE \
  --billing-mode PAY_PER_REQUEST \
  --sse-specification Enabled=true
aws dynamodb wait table-exists --table-name "$TABLE"
echo "Table $TABLE ready. Seed it: python scripts/seed_table.py --table $TABLE --resume-id ${2:-nitin-ray}"
