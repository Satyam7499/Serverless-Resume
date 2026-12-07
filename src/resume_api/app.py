"""Lambda entry point for the API Gateway REST proxy integration."""
from __future__ import annotations

import json
import logging
from decimal import Decimal
from functools import lru_cache

from .repository import ResumeRepository, create_repository

LOG = logging.getLogger()
LOG.setLevel(logging.INFO)

HEADERS = {
    "Content-Type": "application/json",
    "Cache-Control": "public, max-age=300",
    "X-Content-Type-Options": "nosniff",
}


class NotFound(Exception):
    pass


# ---- route handlers: (repository, query params) -> JSON-serialisable body -----------------
def _resume(repo: ResumeRepository, _params: dict) -> dict:
    resume = repo.get_resume()
    if not resume["personal"]:
        raise NotFound("resume data has not been loaded")
    return resume


def _personal(repo: ResumeRepository, _params: dict) -> dict:
    personal = repo.get_section("personal")
    if not personal:
        raise NotFound("personal information not found")
    return {"personal": personal}


def _section(name: str):
    def handle(repo: ResumeRepository, _params: dict) -> dict:
        return {name: repo.get_section(name)}
    return handle


def _skills(repo: ResumeRepository, params: dict) -> dict:
    skills = repo.get_section("skills")
    category = (params.get("category") or "").strip().lower()
    if category:
        skills = [s for s in skills if s["category"].lower() == category]
        if not skills:
            raise NotFound(f"no skill category named '{params['category']}'")
    return {"skills": skills}


ROUTES = {
    "/resume": _resume,
    "/resume/personal": _personal,
    "/resume/experience": _section("experience"),
    "/resume/education": _section("education"),
    "/resume/skills": _skills,
    "/resume/projects": _section("projects"),
}


def _json_default(value):
    if isinstance(value, Decimal):  # DynamoDB returns numbers as Decimal
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError(f"not serialisable: {type(value).__name__}")


def respond(status: int, body: dict) -> dict:
    return {"statusCode": status, "headers": HEADERS, "body": json.dumps(body, default=_json_default)}


@lru_cache(maxsize=1)
def get_repository() -> ResumeRepository:
    return create_repository()  # created once per execution environment, reused while warm


def lambda_handler(event, _context):
    route = ROUTES.get(event.get("resource"))
    if route is None:
        return respond(404, {"error": "unknown endpoint"})
    if event.get("httpMethod") != "GET":
        return respond(405, {"error": "method not allowed"})
    try:
        return respond(200, route(get_repository(), event.get("queryStringParameters") or {}))
    except NotFound as exc:
        return respond(404, {"error": str(exc)})
    except Exception:  # never leak internals to the caller; details go to CloudWatch
        LOG.exception("Unhandled error for %s", event.get("resource"))
        return respond(500, {"error": "internal server error"})
