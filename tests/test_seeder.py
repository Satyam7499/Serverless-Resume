import json
from types import SimpleNamespace
from unittest.mock import patch

from resume_api.items import partition_key
from seeder import handler as seeder

RID = "test-resume"


def keys(table):
    return {i["sk"] for i in table.query(
        KeyConditionExpression="pk = :p", ExpressionAttributeValues={":p": partition_key(RID)})["Items"]}


def test_seed_is_idempotent(table, resume):
    before = keys(table)
    assert seeder.seed(table, RID, resume) == len(before)
    assert keys(table) == before


def test_reseed_removes_stale_items(table, resume):
    resume["projects"].pop()
    seeder.seed(table, RID, resume)
    assert sum(k.startswith("PROJECT#") for k in keys(table)) == len(resume["projects"])


def test_invalid_data_is_rejected_before_writing(table):
    before = keys(table)
    try:
        seeder.seed(table, RID, {"personal": {}})
    except ValueError:
        pass
    assert keys(table) == before


def _cfn_event(request_type):
    return {"RequestType": request_type, "ResponseURL": "https://example.invalid/cfn", "StackId": "stack",
            "RequestId": "req", "LogicalResourceId": "ResumeDataSeed",
            "ResourceProperties": {"TableName": "resume", "ResumeId": RID}}


def _run(request_type):
    with patch("urllib.request.urlopen") as urlopen:
        seeder.handler(_cfn_event(request_type), SimpleNamespace(log_stream_name="stream"))
    return json.loads(urlopen.call_args.args[0].data)


def test_create_reports_success_to_cloudformation(table):
    reply = _run("Create")
    assert reply["Status"] == "SUCCESS" and reply["Data"]["ItemCount"] > 0
    assert reply["PhysicalResourceId"] == f"resume-seed-{RID}"


def test_failure_is_reported_instead_of_hanging_the_stack(table):
    with patch.object(seeder, "load_resume", return_value={"personal": {}}):
        reply = _run("Create")
    assert reply["Status"] == "FAILED" and "personal" in reply["Reason"]


def test_delete_always_succeeds_and_cleans_up(table):
    assert _run("Delete")["Status"] == "SUCCESS"
    assert keys(table) == set()
