#!/usr/bin/env python3
"""Load src/data/resume.json into a DynamoDB table (manual alternative to the deploy-time seeder).

Usage: python scripts/seed_table.py --table <name> --resume-id nitin-ray
"""
import argparse
import sys
from pathlib import Path

import boto3

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from seeder.handler import load_resume, seed  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table", required=True)
    parser.add_argument("--resume-id", default="nitin-ray")
    args = parser.parse_args()
    count = seed(boto3.resource("dynamodb").Table(args.table), args.resume_id, load_resume())
    print(f"Seeded {count} items into {args.table}")


if __name__ == "__main__":
    main()
