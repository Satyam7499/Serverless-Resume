"""Data access: DynamoDB (default) or the bundled resume.json (DATA_SOURCE=json)."""
from __future__ import annotations

import json
import os
from decimal import Decimal
from pathlib import Path
from typing import Protocol

import boto3
from boto3.dynamodb.conditions import Key

from .items import SECTION_PREFIX, build_items, items_to_resume, partition_key

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "resume.json"


class ResumeRepository(Protocol):
    def get_resume(self) -> dict: ...
    def get_section(self, section: str) -> dict | list: ...


class DynamoResumeRepository:
    def __init__(self, table_name: str, resume_id: str):
        self._table = boto3.resource("dynamodb").Table(table_name)
        self._pk = partition_key(resume_id)

    def _query(self, section: str | None = None) -> list[dict]:
        condition = Key("pk").eq(self._pk)
        if section == "personal":
            condition &= Key("sk").eq(SECTION_PREFIX["personal"])
        elif section:
            condition &= Key("sk").begins_with(f"{SECTION_PREFIX[section]}#")
        items, start_key = [], None
        while True:  # follow pagination so large resumes are never truncated
            kwargs = {"KeyConditionExpression": condition, **({"ExclusiveStartKey": start_key} if start_key else {})}
            page = self._table.query(**kwargs)
            items += page["Items"]
            start_key = page.get("LastEvaluatedKey")
            if not start_key:
                return items

    def get_resume(self) -> dict:
        return items_to_resume(self._query())

    def get_section(self, section: str):
        return items_to_resume(self._query(section))[section]


class JsonFileResumeRepository:
    """Reads the packaged JSON file; same ordering rules as DynamoDB (shared mapping code)."""

    def __init__(self, resume_id: str, path: Path = DATA_FILE):
        data = json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)
        self._resume = items_to_resume(build_items(resume_id, data))

    def get_resume(self) -> dict:
        return self._resume

    def get_section(self, section: str):
        return self._resume[section]


def create_repository() -> ResumeRepository:
    resume_id = os.environ.get("RESUME_ID", "default")
    if os.environ.get("DATA_SOURCE", "dynamodb") == "json":
        return JsonFileResumeRepository(resume_id)
    return DynamoResumeRepository(os.environ["TABLE_NAME"], resume_id)
