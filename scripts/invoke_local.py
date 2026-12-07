#!/usr/bin/env python3
"""Call the Lambda handler locally against resume.json (no AWS account needed).

Usage: python scripts/invoke_local.py /resume/skills [category=Languages]
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
os.environ.update(DATA_SOURCE="json", RESUME_ID="local")

from resume_api.app import lambda_handler  # noqa: E402


def main() -> None:
    resource = sys.argv[1] if len(sys.argv) > 1 else "/resume"
    params = dict(arg.split("=", 1) for arg in sys.argv[2:]) or None
    response = lambda_handler({"resource": resource, "httpMethod": "GET", "queryStringParameters": params}, None)
    print(f"HTTP {response['statusCode']}")
    print(json.dumps(json.loads(response["body"]), indent=2))


if __name__ == "__main__":
    main()
