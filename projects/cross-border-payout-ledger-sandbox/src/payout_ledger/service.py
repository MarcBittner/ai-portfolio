import hashlib
import json
import threading
from dataclasses import dataclass, field

from . import fx
from .ledger import Ledger
from .partners import SCENARIOS, Partner, PartnerDown, PartnerTimeout, modes
from .webhooks import Receiver, deliver

ROUTES = ("bankA", "bankB")
MAX_ATTEMPTS = 3
CLOCK0 = 1_800_000_000


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


@dataclass
class World:
    ledger: Ledger = field(default_factory=Ledger)
    quotes: dict[str, dict] = field(default_factory=dict)
    payouts: dict[str, dict] = field(default_factory=dict)
    idem: dict[str, tuple[str, dict]] = field(default_factory=dict)
    partners: dict[str, Partner] = field(default_factory=lambda: {r: Partner(r) for r in ROUTES})
    events: list[dict] = field(default_factory=list)
    deliveries: list[dict] = field(default_factory=list)
    receiver: Receiver = field(default_factory=Receiver)
    recon_runs: dict[str, dict] = field(default_factory=dict)
    breaks: list[dict] = field(default_factory=list)
    now: float = 0.0
    lock: threading.Lock = field(default_factory=threading.Lock)

    def next_id(self, prefix: str, table: dict) -> str:
        return f"{prefix}_{len(table) + 1:04d}"


def new_quote(w: World, src: str, dst: str, amount: int) -> dict:
    try:
        q = fx.make_quote(fx.quote_id(f"{src}{dst}{amount}{len(w.quotes)}"), src, dst, amount, w.now)
    except ValueError as e:
        raise ApiError(422, "invalid_quote", str(e)) from e
    w.quotes[q["id"]] = q
    return q


def emit(w: World, ptype: str, payout: dict) -> None:
    ev = {"id": f"evt_{len(w.events) + 1:04d}", "type": ptype, "data": {"payout": payout["id"], "status": payout["status"]}}
    w.events.append(ev)
    w.deliveries.extend(deliver(ev, w.receiver, CLOCK0 + int(w.now)))


def create_payout(w: World, idem_key: str | None, quote_id: str, beneficiary: str, scenario: str) -> tuple[dict, bool]:
    if not idem_key:
        raise ApiError(400, "idempotency_key_required", "Idempotency-Key header is required on POST /v1/payouts")
    fingerprint = hashlib.sha256(json.dumps([quote_id, beneficiary, scenario]).encode()).hexdigest()
    if idem_key in w.idem:
        fp, stored = w.idem[idem_key]
        if fp != fingerprint:
            raise ApiError(422, "idempotency_key_reuse", "this key was used with a different request body")
        return stored, True
    if scenario not in SCENARIOS:
        raise ApiError(422, "unknown_scenario", f"scenario must be one of {sorted(SCENARIOS)}")
    q = w.quotes.get(quote_id)
    if q is None:
        raise ApiError(404, "quote_not_found", quote_id)
    if w.now > q["expires_at"]:
        raise ApiError(409, "quote_expired", "quote expired; request a new one")
    p = run_payout(w, q, beneficiary, scenario)
    w.idem[idem_key] = (fingerprint, p)
    return p, False


def run_payout(w: World, q: dict, beneficiary: str, scenario: str) -> dict:
    pid = w.next_id("pay", w.payouts)
    p = {"id": pid, "quote": q["id"], "beneficiary": beneficiary, "status": "pending", "send_minor": q["send_minor"], "src": q["src"],
         "dst": q["dst"], "target_minor": q["receive_minor"], "paid_minor": 0, "attempts": [], "scenario": scenario}
    w.payouts[pid] = p
    w.ledger.post(f"{pid}_hold", f"hold {q['send_minor']} {q['src']} from client", [
        ("client", q["src"], -q["send_minor"]), ("fx_position", q["src"], q["send_minor"] - q["fee_minor"]), ("fee_revenue", q["src"], q["fee_minor"])])
    emit(w, "payout.created", p)
    mode = modes(scenario)
    remaining = q["receive_minor"]
    for route in ROUTES:
        attempt = 0
        while remaining > 0 and attempt < MAX_ATTEMPTS:
            attempt += 1
            ref = f"{pid}-{route}"
            try:
                filled = w.partners[route].pay(ref, remaining, mode[route], attempt)
                p["attempts"].append({"route": route, "attempt": attempt, "result": "filled" if filled >= remaining else f"partial {filled}/{remaining}"})
                remaining -= filled
                break
            except PartnerTimeout:
                p["attempts"].append({"route": route, "attempt": attempt, "result": "timeout, retrying with the same reference"})
            except PartnerDown:
                p["attempts"].append({"route": route, "attempt": attempt, "result": "partner down, failing over"})
                break
    p["paid_minor"] = q["receive_minor"] - remaining
    settle(w, p, q)
    emit(w, f"payout.{p['status']}", p)
    return p


def settle(w: World, p: dict, q: dict) -> None:
    paid, target = p["paid_minor"], q["receive_minor"]
    if paid == 0:
        w.ledger.reverse(f"{p['id']}_hold", "payout failed, hold reversed")
        p["status"] = "failed"
        return
    share = q["send_minor"] - q["fee_minor"]
    src_used = share * paid // target
    w.ledger.post(f"{p['id']}_settle", f"settle {paid} {q['dst']} to partners", [
        ("fx_position", q["src"], -src_used), ("fx_counterparty", q["src"], src_used),
        ("fx_counterparty", q["dst"], -paid), ("partner_payable", q["dst"], paid)])
    if paid < target:
        undone = share - src_used
        w.ledger.post(f"{p['id']}_refund", f"refund unfilled {undone} {q['src']}", [("fx_position", q["src"], -undone), ("client", q["src"], undone)])
    p["status"] = "completed" if paid == target else "partially_completed"


def partner_statement(w: World) -> dict[str, int]:
    out: dict[str, int] = {}
    for part in w.partners.values():
        for ref, amt in part.statement().items():
            out[ref.rsplit("-", 1)[0]] = out.get(ref.rsplit("-", 1)[0], 0) + amt
    return out


def reconcile(w: World, day: str, tamper: bool = False) -> dict:
    if day in w.recon_runs:
        return {**w.recon_runs[day], "rerun": True}
    stmt = partner_statement(w)
    if tamper and stmt:
        first = sorted(stmt)[0]
        stmt[first] -= 100
    breaks = []
    for pid, p in sorted(w.payouts.items()):
        theirs = stmt.get(pid, 0)
        if theirs != p["paid_minor"]:
            breaks.append({"payout": pid, "ledger_minor": p["paid_minor"], "partner_minor": theirs, "diff_minor": theirs - p["paid_minor"]})
    run = {"day": day, "checked": len(w.payouts), "breaks": breaks, "rerun": False}
    w.recon_runs[day] = run
    w.breaks.extend(breaks)
    return run
