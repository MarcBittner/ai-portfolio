"""One review, start to finish. It keeps nothing: the browser sends the files and gets the whole answer back."""
import json
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from .contract import Contract, Review
from .decide import day, decide, shown
from .files import MAX_ERRORS, parse_tickets
from .invoice import audit
from .letter import letter
from .tickets import judge

FILES = ("tickets", "events", "invoice", "people", "devices")
SAMPLE = Path(__file__).parent / "sample"


class Ruling(BaseModel):
    id: str = Field(max_length=200)
    note: str = Field(min_length=1, max_length=300)


class Request(BaseModel):
    files: dict[str, str]
    contract: dict
    review: dict
    rulings: list[Ruling] = Field(default=[], max_length=1000)


class Unreadable(Exception):
    def __init__(self, errors: list[dict]):
        self.errors = errors[:MAX_ERRORS]
        self.more = max(0, len(errors) - MAX_ERRORS)


def sample() -> dict:
    terms = json.loads((SAMPLE / "contract.json").read_text())
    return {"files": {f: (SAMPLE / f"{f}.csv").read_text() for f in FILES}, **terms}


def _model(cls, name: str, data: dict, errors: list[dict]):
    try:
        return cls(**data)
    except ValidationError as e:
        for x in e.errors():
            where = ".".join(str(p) for p in x["loc"])
            text = x["msg"].removeprefix("Value error, ")
            errors.append({"file": name, "line": 0, "message": f"{where}: {text}" if where else text})
        return None


def _measure(results: list[dict], key: str) -> dict:
    said = [r[key]["reported"] for r in results]
    real = [r[key]["result"] for r in results]
    return {
        "reported": {"met": said.count("met"), "counted": said.count("met") + said.count("missed")},
        "contract": {"met": real.count("met"), "counted": real.count("met") + real.count("missed")}}


def run(req: Request) -> dict:
    try:
        req.model_dump_json().encode()
    except ValueError:
        raise Unreadable([{"file": "", "line": 0,
                           "message": "A file holds characters that are not text. Save it as UTF-8."}]) from None
    errors: list[dict] = []
    contract = _model(Contract, "contract", req.contract, errors)
    review = _model(Review, "review", req.review, errors)
    if contract and review and contract.renewal_date <= review.today:
        errors.append({"file": "contract", "line": 0, "message": "the renewal date has passed; enter the next one"})
    for name in FILES:
        if not req.files.get(name, "").strip():
            errors.append({"file": name, "line": 0, "message": "the file is empty"})
    if errors:
        raise Unreadable(errors)

    accepted = {r.id for r in req.rulings}
    tickets, wrong = parse_tickets(req.files["tickets"], req.files["events"], contract, review)
    bill, wrong_bill = audit(*(req.files[f] for f in FILES[2:]), contract, review, accepted)
    if wrong or wrong_bill:
        raise Unreadable(wrong + wrong_bill)

    ids = {t.id for t in tickets}
    cal = contract.calendar()
    results = [judge(t, contract, review, accepted, ids, cal) for t in tickets]
    measures = {k: _measure(results, k) for k in ("response", "resolution")}
    decision = decide(contract, review, {k: m["contract"] for k, m in measures.items()}, bill)

    notes = {r.id: r.note for r in req.rulings}
    used = set()
    for f in [f for r in results for f in r["findings"]] + bill["findings"]:
        if f["accepted"]:
            f["note"] = notes[f["id"]]
            used.add(f["id"])

    disputed = [r for r in results if r["changed"] or any(f["accepted"] for f in r["findings"])]
    for r in disputed:
        r["reason"] = _reason(r)
    disputed.sort(key=lambda r: (not r["changed"], -_over(r)))
    said = {k: measures[k]["reported"] for k in measures}
    out = {
        "provider": contract.provider, "period": f"{review.first:%B %Y}", "invoice_number": review.invoice_number,
        "reviewed_on": day(review.today), "credit_tiers": [t.model_dump() for t in contract.credit_tiers],
        "sla_target": contract.sla_target, "measures": measures,
        "reported_rates": {k: shown(_rate(m)) for k, m in said.items()},
        "tickets": disputed, "ticket_count": len(tickets),
        "harmless": sum(1 for r in results if r not in disputed and any(f["can_accept"] for f in r["findings"])),
        "weakest": [_weak(r) for r in sorted(disputed, key=_over) if _weak(r)][:3],
        "invoice": bill, "decision": decision, "stale": sorted(set(notes) - used)}
    out["letter"] = letter(out, contract, review)
    return out


def _rate(m):
    return None if not m["counted"] else 100 * m["met"] / m["counted"]


def _over(r: dict) -> float:
    part = r["resolution"] if r["resolution"]["result"] == "missed" else r["response"]
    return part["used"] / part["target"] - 1


def _reason(r: dict) -> dict:
    live = [f for f in r["findings"] if not f["accepted"]] or r["findings"]
    f = next((f for f in live if f["decisive"]), live[0])
    return {"kind": f["kind"], "label": f["label"]}


def _weak(r: dict) -> dict | None:
    """A dispute that rests on one point, which the provider will go for first."""
    f = next((f for f in r["findings"] if f["decisive"]), None)
    if not r["changed"] or not f:
        return None
    return {"ticket": r["ticket"], "summary": r["summary"], "label": f["label"], "over_percent": round(_over(r) * 100)}
