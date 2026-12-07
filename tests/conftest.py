import json
from decimal import Decimal

import boto3
import pytest
from moto import mock_aws

from resume_api import app
from seeder.handler import DATA_FILE, load_resume, seed

RESUME_ID = "test-resume"


@pytest.fixture
def resume():
    return load_resume(DATA_FILE)


@pytest.fixture
def table(monkeypatch):
    """Mocked DynamoDB table with the same key schema as template.yaml, already seeded."""
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    with mock_aws():
        tbl = boto3.resource("dynamodb").create_table(
            TableName="resume",
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"},
                                  {"AttributeName": "sk", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
            BillingMode="PAY_PER_REQUEST")
        seed(tbl, RESUME_ID, json.loads(DATA_FILE.read_text(), parse_float=Decimal))
        monkeypatch.setenv("TABLE_NAME", "resume")
        monkeypatch.setenv("RESUME_ID", RESUME_ID)
        monkeypatch.setenv("DATA_SOURCE", "dynamodb")
        app.get_repository.cache_clear()
        yield tbl
        app.get_repository.cache_clear()


def api_event(resource, method="GET", params=None):
    """Minimal API Gateway REST proxy event."""
    return {"resource": resource, "path": resource, "httpMethod": method, "queryStringParameters": params}


def call(resource, **kwargs):
    response = app.lambda_handler(api_event(resource, **kwargs), None)
    return response["statusCode"], json.loads(response["body"]), response["headers"]
