import csv
import io
import json
import os
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from . import ai, fixes, score, scrub, store


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.ensure()
    yield


app = FastAPI(title="Denial worklist planner", lifespan=lifespan)
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
DEFAULT_RATE_CENTS = 5200


@app.exception_handler(RequestValidationError)
async def unreadable_request(_: Request, error: RequestValidationError) -> JSONResponse:
    """FastAPI's own error list is not a sentence. Send one instead."""
    first = error.errors()[0]
    where = ".".join(str(part) for part in first["loc"][1:]) or "the request"
    message = first["msg"]
    if first["type"] == "json_invalid":
        message = "the body is not valid JSON"
        where = "the request"
    return JSONResponse({"detail": f"{where}: {message}"}, status_code=422)


def _rate(cents: int) -> int:
    if not 500 <= cents <= 50000:
        raise HTTPException(422, "Biller cost per hour must be between $5.00 and $500.00")
    return cents


def _hours(hours: float) -> float:
    if not 0 <= hours <= 24:
        raise HTTPException(422, "Hours available must be between 0 and 24")
    return hours


def _scored(con, today: date, rate_cents: int, claim_id: int | None = None) -> list[dict]:
    codes, payers = store.reason_codes(con), store.payers(con)
    out = []
    for claim in store.claims(con, claim_id=claim_id):
        code = store.code_for(codes, claim["carc"], claim["rarc"])
        row = score.score(claim, payers[claim["payer_id"]], code, today, rate_cents)
        row.update({"id": claim["id"], "reason_key": code["key"]})
        out.append({"claim": claim, "code": code, "score": row})
    return out


def _window_closed(claim: dict, today: date) -> dict | None:
    left = score.days_left(claim, {"appeal_window_days": claim["appeal_window_days"]}, today)
    if left > 0:
        return None
    return scrub.finding("WINDOW_CLOSED", "error", "denial_date",
                         f"{claim['payer_name']} allows {claim['appeal_window_days']} days to appeal"
                         f" and the denial is dated {claim['denial_date']}. The window closed"
                         f" {-left} day(s) ago.", "appeal")


def _edits(claim: dict, today: date) -> list[dict]:
    """Every edit that holds this claim back, the closed appeal window included."""
    closed = _window_closed(claim, today)
    return ([closed] if closed else []) + scrub.scrub(claim, today)


def _row(item: dict, today: date) -> dict:
    claim, row = item["claim"], item["score"]
    found = _edits(claim, today)
    errors = scrub.blocking(found)
    line = claim["lines"][0] if claim["lines"] else {"cpt": "", "units": 0}
    return {
        **row,
        "claim_number": claim["claim_number"], "patient": claim["patient"]["name"],
        "payer": claim["payer_name"], "claim_type": claim["claim_type"],
        "carc": claim["carc"], "rarc": claim["rarc"], "reason": item["code"]["description"],
        "allowed_cents": claim["allowed_cents"], "cpt": line["cpt"],
        "denial_date": claim["denial_date"].isoformat(),
        "fix_label": fixes.label(row["fix_class"]),
        "errors": len(errors), "warnings": len(found) - len(errors),
        "first_error": errors[0]["code"] if errors else "",
        "edit_classes": sorted({f["fix_class"] for f in errors}),
        "fix_matches_edits": not errors or row["fix_class"] in {f["fix_class"] for f in errors},
        "needs_person": bool(errors) and bool({f["fix_class"] for f in errors} & fixes.NEVER_BULK),
    }


def _batches(items: list[dict], today: date) -> list[dict]:
    groups: dict[tuple, dict] = {}
    for item in items:
        code, claim, row = item["code"], item["claim"], item["score"]
        if not fixes.FIX_CLASSES[code["fix_class"]]["bulk"]:
            continue
        key = (claim["payer_id"], claim["carc"], claim["rarc"])
        group = groups.setdefault(key, {
            "payer_id": claim["payer_id"], "carc": claim["carc"], "rarc": claim["rarc"],
            "payer": claim["payer_name"], "reason": code["description"],
            "fix_class": code["fix_class"], "fix_label": fixes.label(code["fix_class"]),
            "source": fixes.FIX_CLASSES[code["fix_class"]]["source"],
            "claims": 0, "minutes": 0, "expected_cents": 0, "blocked": 0})
        group["claims"] += 1
        group["minutes"] += row["minutes"]
        group["expected_cents"] += row["expected_cents"]
        errors = scrub.blocking(_edits(claim, today))
        if ({f["fix_class"] for f in errors} - {code["fix_class"]}
                or (code["fix_class"] == "npi" and not scrub.npi_valid(claim["directory_npi"]))):
            group["blocked"] += 1
    return sorted((g for g in groups.values() if g["claims"] >= 3),
                  key=lambda g: -g["expected_cents"])


@app.get("/health")
def health() -> dict:
    with store.session() as con:
        count = con.execute("SELECT count(*) AS n FROM claims").fetchone()["n"]
    return {"status": "ok", "database": "sqlite", "claims": count}


@app.get("/api/board")
def board(hours: float = 6.0, rate_cents: int = DEFAULT_RATE_CENTS, q: str = "") -> dict:
    hours, rate_cents = _hours(hours), _rate(rate_cents)
    today = date.today()
    with store.session() as con:
        items = _scored(con, today, rate_cents)
        closed = con.execute(
            "SELECT status, count(*) AS n, COALESCE(sum(allowed_cents),0) AS cents FROM claims"
            " WHERE status <> 'open' GROUP BY status").fetchall()
    rows = [_row(item, today) for item in items]
    the_plan = score.plan(rows, hours)
    chosen = set(the_plan["claim_ids"])
    needle = q.strip().lower()
    shown = [r for r in rows if not needle or needle in r["patient"].lower()
             or needle in r["claim_number"].lower() or needle in r["carc"].lower()
             or needle in r["cpt"].lower()]
    for row in shown:
        row["in_plan"] = row["id"] in chosen
    order = {"deadline": 0, "workable": 1, "negative": 2, "not_workable": 3, "expired": 4}
    shown.sort(key=lambda r: (order[r["bucket"]], -r["yield_cents_per_hour"]))
    buckets: dict[str, dict] = {}
    for row in rows:
        bucket = buckets.setdefault(row["bucket"], {"claims": 0, "allowed_cents": 0, "expected_cents": 0})
        bucket["claims"] += 1
        bucket["allowed_cents"] += row["allowed_cents"]
        bucket["expected_cents"] += row["expected_cents"]
    return {
        "today": today.isoformat(), "hours": hours, "rate_cents": rate_cents, "q": q,
        "open_claims": len(rows), "shown": len(shown), "rows": shown[:120],
        "buckets": buckets, "plan": the_plan, "batches": _batches(items, today),
        "closed": {r["status"]: {"claims": r["n"], "allowed_cents": r["cents"]} for r in closed},
        "deadline_days": score.DEADLINE_DAYS,
    }


def _detail(con, claim_id: int, today: date, rate_cents: int) -> dict:
    items = _scored(con, today, rate_cents, claim_id=claim_id)
    if not items:
        raise HTTPException(404, "No claim with that number")
    claim, code, row = items[0]["claim"], items[0]["code"], items[0]["score"]
    found = _edits(claim, today)
    return {
        "id": claim["id"], "claim_number": claim["claim_number"], "claim_type": claim["claim_type"],
        "status": claim["status"], "status_note": claim["status_note"],
        "patient": {"name": claim["patient"]["name"], "dob": claim["patient"]["dob"].isoformat(),
                    "id": claim["patient_id"]},
        "payer": claim["payer_name"], "payer_id": claim["payer_id"],
        "provider": {"name": claim["provider_name"], "directory_npi": claim["directory_npi"]},
        "dos": claim["dos"].isoformat(), "denial_date": claim["denial_date"].isoformat(),
        "billed_cents": claim["billed_cents"], "allowed_cents": claim["allowed_cents"],
        "carc": claim["carc"], "rarc": claim["rarc"], "remark": claim["remark"],
        "reason": code["description"], "reason_key": code["key"],
        "rendering_npi": claim["rendering_npi"], "prior_auth": claim["prior_auth"],
        "coverage": None if not claim["coverage"] else {
            **{k: (v.isoformat() if isinstance(v, date) else v) for k, v in claim["coverage"].items()}},
        "lines": [{**line, "description": claim["cpt_rules"].get(line["cpt"], {}).get("description", ""),
                   "mue_limit": claim["cpt_rules"].get(line["cpt"], {}).get("mue_limit"),
                   "allowed_modifiers": claim["cpt_rules"].get(line["cpt"], {}).get("allowed_modifiers", []),
                   "allowed_pos": claim["cpt_rules"].get(line["cpt"], {}).get("allowed_pos", [])}
                  for line in claim["lines"]],
        "diagnoses": claim["diagnoses"],
        "findings": found, "blocking": len(scrub.blocking(found)),
        "score": row, "fix_label": fixes.label(row["fix_class"]),
        "coverages": store.coverages_for(con, claim["patient_id"]),
        "audit": store.audit_for(con, claim["id"]),
    }


@app.get("/api/claims/{claim_id}")
def claim_detail(claim_id: int, rate_cents: int = DEFAULT_RATE_CENTS) -> dict:
    with store.session() as con:
        return _detail(con, claim_id, date.today(), _rate(rate_cents))


@app.post("/api/claims/{claim_id}/triage")
def claim_triage(claim_id: int, request: Request, rate_cents: int = DEFAULT_RATE_CENTS) -> dict:
    today = date.today()
    with store.session() as con:
        items = _scored(con, today, _rate(rate_cents), claim_id=claim_id)
        if not items:
            raise HTTPException(404, "No claim with that number")
        claim, code = items[0]["claim"], items[0]["code"]
    found = _edits(claim, today)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0]
    return ai.triage(claim, code, found, visitor)


class CoverageChoice(BaseModel):
    coverage_id: int


@app.post("/api/claims/{claim_id}/coverage")
def set_coverage(claim_id: int, choice: CoverageChoice, rate_cents: int = DEFAULT_RATE_CENTS) -> dict:
    today = date.today()
    with store.WRITE_LOCK, store.session() as con:
        claims = store.claims(con, claim_id=claim_id)
        if not claims:
            raise HTTPException(404, "No claim with that number")
        claim = claims[0]
        if claim["status"] != "open":
            raise HTTPException(409, f"This claim is already {claim['status']}")
        own = {c["id"]: c for c in store.coverages_for(con, claim["patient_id"])}
        if choice.coverage_id not in own:
            raise HTTPException(422, "That coverage belongs to another patient")
        con.execute("UPDATE claims SET coverage_id = ? WHERE id = ?", (choice.coverage_id, claim_id))
        store.log(con, claim_id, "coverage",
                  f"Coverage set to {own[choice.coverage_id]['member_id']}"
                  f" ({own[choice.coverage_id]['relationship']})")
        con.commit()
        return _detail(con, claim_id, today, _rate(rate_cents))


class FieldEdit(BaseModel):
    field: str
    value: str = Field(max_length=40)


@app.post("/api/claims/{claim_id}/field")
def set_field(claim_id: int, edit: FieldEdit, rate_cents: int = DEFAULT_RATE_CENTS) -> dict:
    if edit.field not in ("rendering_npi", "prior_auth"):
        raise HTTPException(422, "Only rendering_npi and prior_auth can be edited here")
    value = edit.value.strip()
    if edit.field == "rendering_npi" and not scrub.npi_valid(value):
        raise HTTPException(422, f"{value or '(empty)'} is not a valid NPI: ten digits whose last"
                                 f" digit matches the check digit")
    if edit.field == "prior_auth" and not value:
        raise HTTPException(422, "Give the authorisation number the payer issued")
    with store.WRITE_LOCK, store.session() as con:
        claims = store.claims(con, claim_id=claim_id)
        if not claims:
            raise HTTPException(404, "No claim with that number")
        if claims[0]["status"] != "open":
            raise HTTPException(409, f"This claim is already {claims[0]['status']}")
        con.execute(f"UPDATE claims SET {edit.field} = ? WHERE id = ?", (value, claim_id))
        store.log(con, claim_id, "edit", f"{edit.field} set to {value}")
        con.commit()
        return _detail(con, claim_id, date.today(), _rate(rate_cents))


def _resubmit(con, claim: dict, today: date, how: str) -> dict | None:
    """None when the claim went out, else the edit that stopped it."""
    errors = scrub.blocking(_edits(claim, today))
    if errors:
        con.execute("UPDATE claims SET status_note = ? WHERE id = ?",
                    (f"{errors[0]['code']}: {errors[0]['message']}", claim["id"]))
        store.log(con, claim["id"], "held", f"{how}: {errors[0]['code']}")
        return errors[0]
    con.execute("UPDATE claims SET status = 'resubmitted', status_note = '', closed_on = date('now')"
                " WHERE id = ?", (claim["id"],))
    store.log(con, claim["id"], "resubmitted", how)
    return None


@app.post("/api/claims/{claim_id}/resubmit")
def resubmit(claim_id: int) -> dict:
    today = date.today()
    with store.WRITE_LOCK, store.session() as con:
        claims = store.claims(con, claim_id=claim_id)
        if not claims:
            raise HTTPException(404, "No claim with that number")
        claim = claims[0]
        if claim["status"] != "open":
            raise HTTPException(409, f"This claim is already {claim['status']}")
        held = _resubmit(con, claim, today, "resubmitted by hand")
        con.commit()
    if held:
        raise HTTPException(409, f"{held['code']}: {held['message']}")
    return {"status": "resubmitted", "claim_number": claim["claim_number"]}


class WriteOff(BaseModel):
    reason: str = Field(min_length=3, max_length=120)


@app.post("/api/claims/{claim_id}/write-off")
def write_off(claim_id: int, body: WriteOff) -> dict:
    with store.WRITE_LOCK, store.session() as con:
        claims = store.claims(con, claim_id=claim_id)
        if not claims:
            raise HTTPException(404, "No claim with that number")
        if claims[0]["status"] != "open":
            raise HTTPException(409, f"This claim is already {claims[0]['status']}")
        con.execute("UPDATE claims SET status = 'written_off', status_note = ?,"
                    " closed_on = date('now') WHERE id = ?", (body.reason.strip(), claim_id))
        store.log(con, claim_id, "written off", body.reason.strip())
        con.commit()
    return {"status": "written_off", "claim_number": claims[0]["claim_number"]}


class BatchWork(BaseModel):
    payer_id: int
    carc: str = Field(max_length=12)
    rarc: str = Field(default="", max_length=12)


@app.post("/api/batches/work")
def work_batch(body: BatchWork, idempotency_key: str = Header(default="", alias="Idempotency-Key")) -> dict:
    key = idempotency_key.strip()[:80]
    if not key:
        raise HTTPException(422, "Send an Idempotency-Key header so a repeat cannot submit twice")
    today = date.today()
    with store.WRITE_LOCK, store.session() as con:
        seen = con.execute("SELECT body FROM idempotency WHERE key = ?", (key,)).fetchone()
        if seen:
            return {**json.loads(seen["body"]), "replayed": True}
        codes, rules = store.reason_codes(con), store.cpt_rules(con)
        code = store.code_for(codes, body.carc, body.rarc)
        if not fixes.FIX_CLASSES[code["fix_class"]]["bulk"]:
            raise HTTPException(422, f"{fixes.label(code['fix_class'])} is never applied in bulk."
                                     f" Open each claim and decide.")
        members = [c for c in store.claims(con)
                   if c["payer_id"] == body.payer_id and c["carc"] == body.carc
                   and c["rarc"] == body.rarc]
        if not members:
            raise HTTPException(404, "No open claim is left in this batch")
        applied, held = [], []
        for claim in members:
            note = _apply(con, claim, code["fix_class"], rules)
            if note:
                held.append({"claim_number": claim["claim_number"], "patient": claim["patient"]["name"],
                             "code": "NO_SOURCE", "message": note, "id": claim["id"]})
                con.execute("UPDATE claims SET status_note = ? WHERE id = ?", (note, claim["id"]))
                store.log(con, claim["id"], "held", f"bulk {code['key']}: {note}")
                continue
            fresh = store.claims(con, claim_id=claim["id"])[0]
            stopped = _resubmit(con, fresh, today, f"bulk fix on {code['key']}")
            if stopped:
                held.append({"claim_number": claim["claim_number"],
                             "patient": claim["patient"]["name"], "code": stopped["code"],
                             "message": stopped["message"], "id": claim["id"]})
            else:
                applied.append({"claim_number": claim["claim_number"],
                                "patient": claim["patient"]["name"], "id": claim["id"]})
        out = {"fix_label": fixes.label(code["fix_class"]), "reason_key": code["key"],
               "applied": applied, "held": held, "replayed": False,
               "applied_count": len(applied), "held_count": len(held),
               "idempotency_key": key}
        con.execute("INSERT INTO idempotency (key, at, body) VALUES (?, datetime('now'), ?)",
                    (key, json.dumps(out)))
        store.log(con, None, "bulk", f"{code['key']} payer {body.payer_id}:"
                                     f" {len(applied)} submitted, {len(held)} held")
        con.commit()
        return out


def _apply(con, claim: dict, fix_class: str, rules: dict) -> str:
    """Apply the one correction bulk work is allowed to make. Returns why it could not."""
    if fix_class == "npi":
        if not scrub.npi_valid(claim["directory_npi"]):
            return (f"The provider directory holds no NPI for {claim['provider_name']},"
                    f" so there is nothing to copy in.")
        con.execute("UPDATE claims SET rendering_npi = ? WHERE id = ?",
                    (claim["directory_npi"], claim["id"]))
        store.log(con, claim["id"], "edit",
                  f"rendering_npi set to {claim['directory_npi']} from the provider directory")
        return ""
    if fix_class == "units":
        for line in claim["lines"]:
            limit = rules.get(line["cpt"], {}).get("mue_limit")
            if limit and line["units"] > limit:
                con.execute("UPDATE claim_lines SET units = ? WHERE claim_id = ? AND position = ?",
                            (limit, claim["id"], line["position"]))
                store.log(con, claim["id"], "edit",
                          f"line {line['position']} units {line['units']} reduced to the limit {limit}")
        return ""
    return f"{fixes.label(fix_class)} is not a bulk correction."


class PastedLine(BaseModel):
    cpt: str = Field(max_length=10)
    modifiers: list[str] = Field(default_factory=list, max_length=4)
    units: int = Field(default=1, ge=0, le=999)
    pos: str = Field(default="11", max_length=2)
    dx_pointers: list[int] = Field(default_factory=lambda: [1], max_length=4)
    charge_cents: int = Field(default=0, ge=0, le=100_000_000)


class PastedDiagnosis(BaseModel):
    position: int = Field(default=1, ge=1, le=12)
    code: str = Field(max_length=10)


class PastedCoverage(BaseModel):
    member_id: str = Field(default="", max_length=30)
    subscriber_name: str = Field(default="", max_length=60)
    subscriber_dob: date | None = None
    relationship: str = Field(default="self", max_length=10)
    payer_id: int = 1
    active_from: date
    active_to: date | None = None
    verified_on: date | None = None


class PastedPatient(BaseModel):
    name: str = Field(max_length=60)
    dob: date


class PastedClaim(BaseModel):
    payer_id: int = Field(ge=1, le=99)
    dos: date
    denial_date: date | None = None
    carc: str = Field(max_length=12)
    rarc: str = Field(default="", max_length=12)
    allowed_cents: int = Field(ge=0, le=100_000_000)
    rendering_npi: str = Field(default="", max_length=20)
    prior_auth: str = Field(default="", max_length=30)
    patient: PastedPatient
    coverage: PastedCoverage | None = None
    lines: list[PastedLine] = Field(min_length=1, max_length=12)
    diagnoses: list[PastedDiagnosis] = Field(default_factory=list, max_length=12)


@app.post("/api/check")
def check_pasted(body: dict, hours: float = 6.0, rate_cents: int = DEFAULT_RATE_CENTS) -> dict:
    """Scrub and score a claim the reader pasted. Nothing is stored."""
    hours, rate_cents = _hours(hours), _rate(rate_cents)
    try:
        pasted = PastedClaim.model_validate(body)
    except ValidationError as error:
        first = error.errors()[0]
        where = ".".join(str(p) for p in first["loc"]) or "the claim"
        raise HTTPException(422, f"{where}: {first['msg']}") from None
    today = date.today()
    with store.session() as con:
        codes, payers, rules = store.reason_codes(con), store.payers(con), store.cpt_rules(con)
        if pasted.payer_id not in payers:
            raise HTTPException(422, f"payer_id {pasted.payer_id} is not one of"
                                     f" {', '.join(str(i) for i in payers)}")
        if store.reason_key(pasted.carc, pasted.rarc) not in codes and pasted.carc not in codes:
            raise HTTPException(422, f"{pasted.carc} is not a reason code this practice tracks:"
                                     f" {', '.join(sorted({c['carc'] for c in codes.values()}))}")
        code = store.code_for(codes, pasted.carc, pasted.rarc)
        claim = {
            "payer_id": pasted.payer_id, "dos": pasted.dos,
            "denial_date": pasted.denial_date or today,
            "allowed_cents": pasted.allowed_cents, "carc": pasted.carc, "rarc": pasted.rarc,
            "rendering_npi": pasted.rendering_npi, "prior_auth": pasted.prior_auth,
            "patient": {"name": pasted.patient.name, "dob": pasted.patient.dob},
            "coverage": None if not pasted.coverage else {
                **pasted.coverage.model_dump(), "id": 0},
            "lines": [{**line.model_dump(), "position": i + 1}
                      for i, line in enumerate(pasted.lines)],
            "diagnoses": [d.model_dump() for d in pasted.diagnoses],
            "cpt_rules": rules,
        }
        found = scrub.scrub(claim, today)
        row = score.score(claim, payers[pasted.payer_id], code, today, rate_cents)
        board_rows = [_row(item, today) for item in _scored(con, today, rate_cents)]
    row["id"] = 0
    ordered = [r["id"] for r in score.order(board_rows + [row])]
    return {"findings": found, "blocking": len(scrub.blocking(found)), "score": row,
            "reason": code["description"], "reason_key": code["key"],
            "fix_label": fixes.label(row["fix_class"]),
            "rank": ordered.index(0) + 1 if 0 in ordered else 0,
            "of": len(ordered), "hours": hours}


@app.get("/api/plan/export")
def export_plan(hours: float = 6.0, rate_cents: int = DEFAULT_RATE_CENTS) -> Response:
    hours, rate_cents = _hours(hours), _rate(rate_cents)
    today = date.today()
    with store.session() as con:
        rows = [_row(item, today) for item in _scored(con, today, rate_cents)]
    the_plan = score.plan(rows, hours)
    by_id = {r["id"]: r for r in rows}
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["order", "claim_number", "patient", "payer", "carc", "rarc", "reason",
                     "fix", "minutes", "allowed", "expected", "per_biller_hour", "days_left",
                     "bucket", "open_edits", "first_edit", "needs_a_person"])
    for position, claim_id in enumerate(the_plan["claim_ids"], start=1):
        row = by_id[claim_id]
        writer.writerow([position, row["claim_number"], row["patient"], row["payer"], row["carc"],
                         row["rarc"], row["reason"], row["fix_label"], row["minutes"],
                         f"{row['allowed_cents'] / 100:.2f}", f"{row['expected_cents'] / 100:.2f}",
                         f"{row['yield_cents_per_hour'] / 100:.2f}", row["days_left"],
                         row["bucket"], row["errors"], row["first_error"],
                         "yes" if row["needs_person"] else "no"])
    return Response(
        content=buffer.getvalue(), media_type="text/csv; charset=utf-8",
        headers={"Cache-Control": "private, no-store",
                 "Content-Disposition": f'attachment; filename="work-plan-{today.isoformat()}.csv"'})


def example_claim(today: date) -> dict:
    """A claim shaped the way the paste box expects, with dates around today."""
    return {
        "payer_id": 1, "dos": (today - timedelta(40)).isoformat(),
        "denial_date": (today - timedelta(12)).isoformat(),
        "carc": "CO-16", "rarc": "N290", "allowed_cents": 21400,
        "rendering_npi": "1234567890", "prior_auth": "",
        "patient": {"name": "Rosa Varga", "dob": "1988-02-09"},
        "coverage": {"member_id": "NS100777", "subscriber_name": "Rosa Varga",
                     "subscriber_dob": "1988-02-09", "relationship": "self", "payer_id": 1,
                     "active_from": (today - timedelta(500)).isoformat(), "active_to": None,
                     "verified_on": (today - timedelta(20)).isoformat()},
        "lines": [{"cpt": "99215", "modifiers": ["25"], "units": 1, "pos": "11",
                   "dx_pointers": [1], "charge_cents": 24500}],
        "diagnoses": [{"position": 1, "code": "M54.50"}],
    }


@app.get("/api/reference")
def reference() -> dict:
    with store.session() as con:
        return {
            "example_claim": example_claim(date.today()),
            "payers": list(store.payers(con).values()),
            "reason_codes": sorted(store.reason_codes(con).values(), key=lambda c: c["key"]),
            "cpt_rules": sorted(store.cpt_rules(con).values(), key=lambda r: r["cpt"]),
            "fix_classes": fixes.FIX_CLASSES,
        }


@app.post("/api/reset")
def reset() -> dict:
    store.reset()
    with store.session() as con:
        return {"status": "reset",
                "claims": con.execute("SELECT count(*) AS n FROM claims").fetchone()["n"]}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
