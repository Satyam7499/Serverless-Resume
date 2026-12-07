import pytest

from conftest import call
from resume_api import app
from resume_api.repository import JsonFileResumeRepository

ENDPOINTS = {"/resume/personal": "personal", "/resume/experience": "experience",
             "/resume/education": "education", "/resume/skills": "skills", "/resume/projects": "projects"}


@pytest.mark.parametrize("path,key", ENDPOINTS.items())
def test_every_endpoint_returns_its_section(table, path, key):
    status, body, headers = call(path)
    assert status == 200 and body[key]
    assert headers["Content-Type"] == "application/json"
    assert headers["X-Content-Type-Options"] == "nosniff"


def test_full_resume_has_all_sections(table):
    status, body, _ = call("/resume")
    assert status == 200
    assert set(body) == {"personal", "experience", "education", "skills", "projects"}
    assert body["personal"]["name"] == "Nitin Ray"


def test_list_order_is_preserved_from_the_json_file(table, resume):
    _, body, _ = call("/resume/experience")
    assert [e["company"] for e in body["experience"]] == [e["company"] for e in resume["experience"]]


def test_decimal_numbers_serialise_as_json_numbers(table):
    _, body, _ = call("/resume/education")
    assert body["education"][0]["cgpa"] == 8.15


def test_skill_category_filter_is_case_insensitive(table):
    status, body, _ = call("/resume/skills", params={"category": "LANGUAGES"})
    assert status == 200 and [s["category"] for s in body["skills"]] == ["Languages"]


def test_unknown_skill_category_is_404(table):
    status, body, _ = call("/resume/skills", params={"category": "cooking"})
    assert status == 404 and "cooking" in body["error"]


def test_unknown_endpoint_and_wrong_method(table):
    assert call("/resume/secrets")[0] == 404
    assert call("/resume", method="POST")[0] == 405


def test_empty_table_gives_404_not_500(table):
    from seeder.handler import clear
    clear(table, "test-resume")
    assert call("/resume")[0] == 404
    assert call("/resume/personal")[0] == 404


def test_internal_errors_do_not_leak_details(table, monkeypatch):
    class Broken:
        def get_resume(self):
            raise RuntimeError("secret table arn")
    monkeypatch.setattr(app, "create_repository", lambda: Broken())
    status, body, _ = call("/resume")
    assert status == 500 and body == {"error": "internal server error"}


def test_json_file_source_matches_dynamodb(table):
    """DATA_SOURCE=json (local mode) must behave exactly like the DynamoDB-backed API."""
    from_dynamo = app.get_repository().get_resume()
    assert JsonFileResumeRepository("test-resume").get_resume() == from_dynamo
