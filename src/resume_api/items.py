"""Mapping between the resume JSON document and DynamoDB items.

Table design (single table, one item per resume entry):
    pk  (partition key)  RESUME#<resume_id>          groups everything for one person
    sk  (sort key)       <SECTION>#<index>#<slug>     e.g. EXPERIENCE#001#elyx-digital

One Query on `pk` returns the whole resume; adding `begins_with(sk, "SKILL#")`
returns a single section. The zero-padded index keeps the original list order.
"""
from __future__ import annotations

import re

# API section name -> sort-key prefix
SECTION_PREFIX = {
    "personal": "PERSONAL",
    "experience": "EXPERIENCE",
    "education": "EDUCATION",
    "skills": "SKILL",
    "projects": "PROJECT",
}
# Field used to build a readable slug in the sort key of list sections
LABEL_FIELD = {"experience": "company", "education": "institution", "skills": "category", "projects": "name"}


def partition_key(resume_id: str) -> str:
    return f"RESUME#{resume_id}"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


def validate_resume(resume: dict) -> None:
    """Fail early (at deploy/seed time) rather than serving a broken API."""
    if not isinstance(resume.get("personal"), dict) or not resume["personal"].get("name"):
        raise ValueError("resume.personal must be an object with a 'name'")
    for section, label in LABEL_FIELD.items():
        entries = resume.get(section)
        if not isinstance(entries, list):
            raise ValueError(f"resume.{section} must be a list")
        for entry in entries:
            if not isinstance(entry, dict) or not entry.get(label):
                raise ValueError(f"every entry in resume.{section} needs a '{label}'")


def build_items(resume_id: str, resume: dict) -> list[dict]:
    validate_resume(resume)
    pk = partition_key(resume_id)
    items = [{"pk": pk, "sk": SECTION_PREFIX["personal"], "section": "personal", "data": resume["personal"]}]
    for section, label in LABEL_FIELD.items():
        for index, entry in enumerate(resume[section], start=1):
            sk = f"{SECTION_PREFIX[section]}#{index:03d}#{_slug(entry[label])}"
            items.append({"pk": pk, "sk": sk, "section": section, "data": entry})
    return items


def items_to_resume(items: list[dict]) -> dict:
    """Inverse of build_items; input order does not matter."""
    resume: dict = {"personal": {}, **{section: [] for section in LABEL_FIELD}}
    for item in sorted(items, key=lambda i: i["sk"]):
        if item["section"] == "personal":
            resume["personal"] = item["data"]
        else:
            resume[item["section"]].append(item["data"])
    return resume
