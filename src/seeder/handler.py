"""CloudFormation custom resource: loads data/resume.json into DynamoDB during deployment.

Create/Update: upsert every item, then remove stale items of this resume.
Delete: best-effort cleanup. A response is always sent so the stack never hangs.
"""
from __future__ import annotations

import json
import logging
import urllib.request
from decimal import Decimal
from pathlib import Path

import boto3
from boto3.dynamodb.conditions import Key

from resume_api.items import build_items, partition_key

LOG = logging.getLogger()
LOG.setLevel(logging.INFO)
DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "resume.json"


def load_resume(path: Path = DATA_FILE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)  # DynamoDB has no float type


def _existing_sort_keys(table, pk: str) -> set[str]:
    keys, kwargs = set(), {"KeyConditionExpression": Key("pk").eq(pk), "ProjectionExpression": "pk, sk"}
    while True:
        page = table.query(**kwargs)
        keys |= {item["sk"] for item in page["Items"]}
        if "LastEvaluatedKey" not in page:
            return keys
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def seed(table, resume_id: str, resume: dict) -> int:
    items = build_items(resume_id, resume)
    pk = partition_key(resume_id)
    stale = _existing_sort_keys(table, pk) - {item["sk"] for item in items}
    with table.batch_writer() as batch:
        for item in items:
            batch.put_item(Item=item)
        for sk in stale:
            batch.delete_item(Key={"pk": pk, "sk": sk})
    return len(items)


def clear(table, resume_id: str) -> None:
    pk = partition_key(resume_id)
    with table.batch_writer() as batch:
        for sk in _existing_sort_keys(table, pk):
            batch.delete_item(Key={"pk": pk, "sk": sk})


def send_response(event: dict, context, status: str, data: dict, reason: str = "") -> None:
    """Report the result to CloudFormation through the pre-signed URL (no extra libraries needed)."""
    body = json.dumps({
        "Status": status,
        "Reason": reason or f"See CloudWatch log stream {context.log_stream_name}",
        "PhysicalResourceId": f"resume-seed-{event['ResourceProperties']['ResumeId']}",
        "StackId": event["StackId"], "RequestId": event["RequestId"],
        "LogicalResourceId": event["LogicalResourceId"], "Data": data,
    }).encode()
    request = urllib.request.Request(event["ResponseURL"], data=body, method="PUT",
                                     headers={"Content-Type": "", "Content-Length": str(len(body))})
    urllib.request.urlopen(request, timeout=10)  # noqa: S310 (URL is supplied by CloudFormation)


def handler(event, context):
    props = event["ResourceProperties"]
    table = boto3.resource("dynamodb").Table(props["TableName"])
    try:
        if event["RequestType"] == "Delete":
            try:
                clear(table, props["ResumeId"])
            except Exception:  # table may already be gone; never block stack deletion
                LOG.warning("Cleanup skipped", exc_info=True)
            send_response(event, context, "SUCCESS", {})
        else:
            count = seed(table, props["ResumeId"], load_resume())
            LOG.info("Seeded %d items", count)
            send_response(event, context, "SUCCESS", {"ItemCount": count})
    except Exception as exc:
        LOG.exception("Seeding failed")
        send_response(event, context, "FAILED", {}, reason=str(exc)[:500])
