"""Flask service for partner teams. Reads go through versioned SQL views, writes through the Django core."""

import hashlib
import json
from datetime import date

from django.db import close_old_connections, connection, transaction
from flask import Flask, jsonify, request

from platform_core import migration
from platform_core.models import Application, IdempotencyKey

from . import contracts

SUNSET = "Wed, 30 Jun 2027 00:00:00 GMT"


def problem(status: int, title: str, **extra):
    response = jsonify({"type": "about:blank", "title": title, "status": status, **extra})
    response.status_code = status
    response.mimetype = "application/problem+json"
    return response


def rows(version: str, where: str, params: list) -> list[dict]:
    view = {"v1": "partner_v1", "v2": "partner_v2"}[version]
    with connection.cursor() as cur:
        cur.execute(f"SELECT * FROM {view} WHERE {where}", params)
        names = [c[0] for c in cur.description]
        return [dict(zip(names, r, strict=True)) for r in cur.fetchall()]


def shape(version: str, row: dict) -> dict:
    if version == "v1":
        return row
    reasons = row["decision_reasons"]
    return {
        "id": row["id"],
        "reference": row["reference"],
        "applicant": {
            "given_name": row["given_name"],
            "family_name": row["family_name"],
            "birth_date": row["birth_date"].isoformat(),
        },
        "category": row["category"],
        "status": row["status"],
        "stay_days": row["stay_days"],
        "decision_reasons": json.loads(reasons) if isinstance(reasons, str) else reasons,
    }


def etag(row: dict) -> str:
    return f'"{row["id"]}-{row["row_version"]}"'


def one(version: str, app_id: int, status: int = 200):
    found = rows(version, "id = %s", [app_id])
    if not found:
        return problem(404, "No such application")
    response = jsonify(shape(version, found[0]))
    response.status_code = status
    if version == "v2":
        response.headers["ETag"] = etag(found[0])
    return response


def create_app() -> Flask:
    app = Flask(__name__)

    @app.teardown_request
    def release(_exc):
        if not connection.in_atomic_block:
            close_old_connections()

    @app.after_request
    def version_headers(response):
        if request.path.startswith("/v1/"):
            response.headers["Deprecation"] = "true"
            response.headers["Sunset"] = SUNSET
            response.headers["Link"] = '</partner/v2/applications>; rel="successor-version"'
        return response

    @app.errorhandler(404)
    def missing(_exc):
        return problem(404, "Not found")

    @app.errorhandler(405)
    def method(_exc):
        return problem(405, "Method not allowed")

    @app.get("/<any(v1,v2):version>/openapi.json")
    def spec(version):
        return jsonify(contracts.openapi(version))

    @app.get("/<any(v1,v2):version>/applications")
    def listing(version):
        after = request.args.get("after", 0, type=int)
        limit = min(max(request.args.get("limit", 5, type=int), 1), 50)
        found = rows(version, "id > %s ORDER BY id LIMIT %s", [after, limit + 1])
        page = found[:limit]
        return jsonify(
            {"items": [shape(version, r) for r in page], "next": page[-1]["id"] if len(found) > limit else None}
        )

    @app.get("/<any(v1,v2):version>/applications/<int:app_id>")
    def detail(version, app_id):
        return one(version, app_id)

    @app.post("/v2/applications")
    def intake():
        key = request.headers.get("Idempotency-Key", "")[:80]
        if not key:
            return problem(400, "Idempotency-Key header is required")
        body = request.get_json(silent=True)
        errors = contracts.validate(body, contracts.INTAKE)
        if not errors:
            try:
                born = date.fromisoformat(body["birth_date"])
            except ValueError:
                errors = ["$.birth_date: expected YYYY-MM-DD"]
        if not errors and not 1 <= body["stay_days"] <= 3650:
            errors = ["$.stay_days: must be between 1 and 3650"]
        if not errors:
            errors = [
                f"$.{k}: must be 1 to 60 characters"
                for k in ("given_name", "family_name")
                if not 0 < len(body[k]) <= 60
            ]
        if errors:
            return problem(422, "Body does not match the contract", errors=errors)
        digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        with transaction.atomic():
            # The key's primary key serialises concurrent retries: the second insert waits, then finds the row.
            claim, created = IdempotencyKey.objects.get_or_create(key=key, defaults={"request_hash": digest})
            if created:
                record = Application.objects.create(
                    reference="WEB-" + hashlib.sha256(key.encode()).hexdigest()[:12].upper(),
                    given_name=body["given_name"],
                    family_name=body["family_name"],
                    birth_date=born,
                    category=body["category"],
                    stay_days=body["stay_days"],
                )
                claim.reference = record.reference
                claim.save(update_fields=["reference"])
        if claim.request_hash != digest:
            return problem(409, "Idempotency-Key was already used with a different body")
        app_id = Application.objects.get(reference=claim.reference).id
        return one("v2", app_id, 201 if created else 200)

    @app.post("/v2/applications/<int:app_id>/adjudicate")
    def decide(app_id):
        # A compressing proxy may hand the partner a weak copy (W/"…") of the ETag.
        sent = request.headers.get("If-Match", "").removeprefix("W/")
        if not sent:
            return problem(428, "If-Match header is required")
        with transaction.atomic():
            current = Application.objects.select_for_update().filter(id=app_id).first()
            if current is None:
                return problem(404, "No such application")
            if sent != f'"{current.id}-{current.row_version}"':
                return problem(412, "The application changed since you read it")
            migration.adjudicate(app_id)
        return one("v2", app_id)

    @app.get("/contract-check")
    def contract_check():
        live = {}
        for version in ("v1", "v2"):
            sample = [shape(version, r) for r in rows(version, "true ORDER BY id LIMIT 50", [])]
            live[version] = {
                "responses_checked": len(sample),
                "errors": [e for item in sample for e in contracts.validate(item, contracts.SCHEMAS[version])],
            }
        gate = {
            name: contracts.breaking_changes(contracts.SCHEMAS["v2"], schema)
            for name, schema in contracts.proposals().items()
        }
        return jsonify(
            {
                "live": live,
                "proposed_v2_changes": {
                    name: {"allowed_in_v2": not found, "breaks": found} for name, found in gate.items()
                },
            }
        )

    return app
