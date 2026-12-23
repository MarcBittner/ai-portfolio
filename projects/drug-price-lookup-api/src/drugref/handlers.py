"""AWS Lambda handlers for an API Gateway HTTP API (payload format 2.0)."""
import functools
import json
import logging
import time
from datetime import date

from . import assistant, db

log = logging.getLogger("drugref")
log.setLevel(logging.INFO)

ROLES = ("member_services", "analyst")


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


def respond(status: int, body: dict) -> dict:
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(body, default=str)}


def api(*allowed):
    def wrap(fn):
        @functools.wraps(fn)
        def handler(event, context=None):
            start = time.perf_counter()
            ctx = event.get("requestContext") or {}
            claims = ((ctx.get("authorizer") or {}).get("jwt") or {}).get("claims") or {}
            role = claims.get("role")
            try:
                if role not in ROLES:
                    raise ApiError(401, "Sign in is required")
                if role not in allowed:
                    raise ApiError(403, "Your role cannot use this")
                out = respond(200, fn(event, role))
            except ApiError as e:
                out = respond(e.status, {"error": e.message})
            except Exception:
                log.exception("request failed id=%s", ctx.get("requestId"))
                out = respond(500, {"error": "Something failed on our side", "request_id": ctx.get("requestId")})
            log.info(json.dumps({"request_id": ctx.get("requestId"), "handler": fn.__name__, "role": role,
                                 "status": out["statusCode"], "ms": round((time.perf_counter() - start) * 1000, 1)}))
            return out
        return handler
    return wrap


def parse_date(text: str | None) -> date:
    if not text:
        return date.today()
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ApiError(400, "as_of must be a date like 2026-12-15") from None


PRICE_SQL = {
    "list": "SELECT unit_price, effective_date, source_file, source, received FROM approved.list_prices "
            "WHERE ndc = %s AND effective_date <= %s ORDER BY effective_date DESC LIMIT 1",
    "net": "SELECT unit_price, effective_date, source_file, source, received FROM approved.net_prices "
           "WHERE ndc = %s AND effective_date <= %s ORDER BY effective_date DESC LIMIT 1",
}
DRUG_FIELDS = ("ndc", "brand", "generic", "strength", "form", "kind")
APPROVED_FIELDS = {
    "member_services": (*DRUG_FIELDS, "as_of", "list_price"),
    "analyst": (*DRUG_FIELDS, "as_of", "list_price", "plan_net_price"),
}


def price_record(role: str, ndc: str, as_of: date) -> dict:
    found = db.read(role, "SELECT ndc, brand, generic, strength, form, kind FROM approved.drugs WHERE ndc = %s", (ndc,))
    if not found:
        raise ApiError(404, "No drug with that NDC")
    record = dict(found[0], as_of=as_of.isoformat())
    for key, field in (("list", "list_price"), ("net", "plan_net_price")):
        if field not in APPROVED_FIELDS[role]:
            continue
        rows = db.read(role, PRICE_SQL[key], (ndc, as_of))
        record[field] = None
        if rows:
            r = rows[0]
            record[field] = {"unit_price": str(r["unit_price"]), "effective_date": r["effective_date"].isoformat(),
                             "source_file": r["source_file"], "source": r["source"],
                             "file_received": r["received"].isoformat()}
    return record


@api(*ROLES)
def list_drugs(event, role):
    term = (event.get("queryStringParameters") or {}).get("q", "").strip()[:60]
    like = "%" + term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    return {"drugs": db.read(role, "SELECT ndc, brand, generic, strength, form, kind FROM approved.drugs "
                                   "WHERE brand ILIKE %s OR generic ILIKE %s OR ndc ILIKE %s ORDER BY brand",
                             (like, like, like))}


@api(*ROLES)
def drug_price(event, role):
    ndc = (event.get("pathParameters") or {}).get("ndc", "")
    return price_record(role, ndc, parse_date((event.get("queryStringParameters") or {}).get("as_of")))


@api("analyst")
def price_files(event, role):
    files = db.read(role, "SELECT id, name, source, price_type, received, rows_expected, rows_read, rows_loaded "
                          "FROM approved.price_files ORDER BY received")
    rejects = db.read(role, "SELECT file_id, line, ndc, reason FROM approved.rejected_rows ORDER BY file_id, line")
    for f in files:
        f["rejected"] = [r for r in rejects if r["file_id"] == f["id"]]
        problems = []
        if f["rows_read"] != f["rows_expected"]:
            problems.append(f"expected {f['rows_expected']} rows, got {f['rows_read']}")
        if f["rejected"]:
            problems.append(f"{len(f['rejected'])} rejected")
        f["status"] = "Needs review: " + ", ".join(problems) if problems else "Loaded clean"
    return {"files": files}


def body_of(event) -> dict:
    try:
        body = json.loads(event.get("body") or "{}")
    except ValueError:
        raise ApiError(400, "Body must be JSON") from None
    if not isinstance(body, dict):
        raise ApiError(400, "Body must be a JSON object")
    return body


@api(*ROLES)
def ask(event, role):
    body = body_of(event)
    question = str(body.get("question") or "").strip()[:300]
    if not question:
        raise ApiError(400, "question is required")
    visitor = str((event.get("headers") or {}).get("x-visitor-id", ""))[:64]
    return assistant.answer(role, question, parse_date(body.get("as_of")), visitor)


@api(*ROLES)
def known_answers(event, role):
    return assistant.run_checks(bool(body_of(event).get("live")))


@api(*ROLES)
def test_answer(event, role):
    """Runs the answer check over a sentence the caller supplies, to show what gets blocked."""
    body = body_of(event)
    record = price_record(role, str(body.get("ndc") or ""), parse_date(body.get("as_of")))
    failures = assistant.problems(str(body.get("text") or "")[:600], record)
    return {"allowed": not failures, "failures": failures}


ROUTES = {
    ("GET", "/drugs"): list_drugs,
    ("GET", "/drugs/{ndc}/price"): drug_price,
    ("GET", "/files"): price_files,
    ("POST", "/ask"): ask,
    ("POST", "/checks"): known_answers,
    ("POST", "/answer-test"): test_answer,
}
