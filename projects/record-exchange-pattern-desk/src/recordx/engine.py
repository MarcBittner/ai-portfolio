"""The shared exchange pattern (contract, tokenize, match, policy, deliver, audit) and each pod's own pipeline."""

import hashlib
import hmac
import json
import re
from dataclasses import dataclass

from .data import CHART, INDEX, PODS, Pod

# Demo keys for invented data; a real deployment reads them from a key service.
TOKEN_KEY = b"demo-token-key-v1"
ROTATED_KEY = b"demo-token-key-v2"

# Minimum necessary: the only fields each purpose of use may receive.
ALLOWED = {
    "treatment": ("first", "last", "dob", "diagnosis", "service_date", "clinical_note"),
    "payment": ("first", "last", "dob", "member_id", "diagnosis", "service_date"),
    "research": ("patient_token", "birth_year", "zip3", "diagnosis"),
}
MAX_ATTEMPTS = 3


@dataclass(frozen=True)
class Rules:
    iso_dates_only: bool = False
    purpose_required: bool = False
    token_key: bytes = TOKEN_KEY


CHANGES = {
    "iso_dates": {
        "title": "Require ISO dates at the contract",
        "why": "One date format everywhere, and the shared code stops guessing day against month.",
        "rules": Rules(iso_dates_only=True),
    },
    "purpose": {
        "title": "Require a purpose of use on every request",
        "why": "Access policy should never rest on a default the pod did not send.",
        "rules": Rules(purpose_required=True),
    },
    "rotate_key": {
        "title": "Rotate the tokenization key",
        "why": "Routine key rotation limits what a leaked key can unlock.",
        "rules": Rules(token_key=ROTATED_KEY),
    },
}


def norm_name(value: str) -> str:
    return re.sub(r"[^a-z]", "", value.lower())


def to_iso(value: str, fmt: str) -> str:
    if fmt == "us":
        m, d, y = value.split("/")
        return f"{y}-{m}-{d}"
    if fmt == "compact":
        return f"{value[:4]}-{value[4:6]}-{value[6:]}"
    return value


def token(key: bytes, *parts: str) -> str:
    return "tok_" + hmac.new(key, "|".join(parts).encode(), hashlib.sha256).hexdigest()[:12]


def patient_token(key: bytes, p: dict) -> str:
    return token(key, norm_name(p["first"]), norm_name(p["last"]), p["dob"])


def canonical(pod: Pod, rec: dict) -> dict:
    return {k: rec[source] for k, source in pod.mapping.items()}


class Receiver:
    """The partner endpoint. It only dedupes when the sender gives it an idempotency key."""

    def __init__(self) -> None:
        self.copies: list[str] = []
        self.seen: set[str] = set()

    def post(self, request_id: str, fault: str | None, attempt: int, idem: str | None) -> bool:
        if fault == "partner_down":
            return False
        if idem is None or idem not in self.seen:
            self.copies.append(request_id)
            if idem:
                self.seen.add(idem)
        return not (fault == "ack_lost" and attempt == 1)


def deliver(rx: Receiver, request_id: str, fault: str | None, idem: str | None) -> tuple[bool, int]:
    for attempt in range(1, MAX_ATTEMPTS + 1):
        if rx.post(request_id, fault, attempt, idem):
            return True, attempt
    return False, MAX_ATTEMPTS


class Audit:
    """Append-only trail where each entry hashes the one before it."""

    def __init__(self) -> None:
        self.entries: list[dict] = []

    def add(self, request_id: str, stage: str, detail: str) -> None:
        prev = self.entries[-1]["hash"] if self.entries else "0" * 16
        body = {"seq": len(self.entries) + 1, "request_id": request_id, "stage": stage, "detail": detail, "prev": prev}
        digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
        self.entries.append({**body, "hash": digest})


def verify_chain(entries: list[dict]) -> bool:
    prev = "0" * 16
    for e in entries:
        body = {k: e[k] for k in ("seq", "request_id", "stage", "detail", "prev")}
        if e["prev"] != prev or hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16] != e["hash"]:
            return False
        prev = e["hash"]
    return True


def truth(c: dict) -> dict | None:
    """Ground truth for scoring: the one patient with this name and birth date."""
    hits = [p for p in INDEX if (norm_name(p["first"]), norm_name(p["last"]), p["dob"]) == (
        norm_name(c["first"]), norm_name(c["last"]), c["dob"])]
    return hits[0] if len(hits) == 1 else None


def _own_match(rule: str, c: dict) -> dict | None:
    if rule == "mrn_only":
        return next((p for p in INDEX if p["mrn"] == c["mrn"]), None)
    if rule == "name_only":
        return next((p for p in INDEX if (p["first"], p["last"]) == (c["first"], c["last"])), None)
    # Compares names as typed, so casing and hyphens break the match.
    return next((p for p in INDEX if (p["first"], p["last"], p["dob"]) == (c["first"], c["last"], c["dob"])), None)


def _full_record(p: dict) -> dict:
    return {**{k: p[k] for k in ("first", "last", "dob", "zip", "mrn")}, **CHART[p["pid"]]}


def _minimum(purpose: str, p: dict, key: bytes) -> dict:
    full = {**_full_record(p), "patient_token": patient_token(key, p), "birth_year": p["dob"][:4],
            "zip3": p["zip"][:3]}
    return {k: full[k] for k in ALLOWED[purpose]}


def run(pod_key: str, shared: bool, rules: Rules = Rules()) -> dict:
    pod = PODS[pod_key]
    rx, audit, rows = Receiver(), Audit(), []
    for rec in pod.records:
        rid, fault = rec["request_id"], rec["_fault"]
        c = canonical(pod, rec)
        c["raw_dob"] = c["dob"]
        c["dob"] = to_iso(c["dob"], pod.date_format)
        row = {"request_id": rid, "patient": f"{c['first']} {c['last']}", "outcome": "", "note": "", "attempts": 0,
               "matched": None, "wrong_patient": False, "missed": False, "extra_fields": [], "exposed": [],
               "payload": None}
        rows.append(row)

        if shared:
            if rules.iso_dates_only and c["raw_dob"] != c["dob"]:
                row.update(outcome="rejected", note=f"Contract: birth date {c['raw_dob']} is not ISO")
                audit.add(rid, "contract", "rejected: birth date format")
                continue
            if rules.purpose_required and not pod.sends_purpose:
                row.update(outcome="rejected", note="Contract: no purpose of use sent")
                audit.add(rid, "contract", "rejected: purpose missing")
                continue
            audit.add(rid, "contract", "accepted")
            incoming = patient_token(rules.token_key, c)
            audit.add(rid, "tokenize", incoming)
            hits = [p for p in INDEX if patient_token(rules.token_key, p) == incoming]
            match = hits[0] if len(hits) == 1 else None
        else:
            match = _own_match(pod.own_match, c)

        expected = truth(c)
        if match is None:
            row.update(outcome="review", note="No single match: sent to a person")
            row["missed"] = expected is not None
            if shared:
                audit.add(rid, "match", "no single match, queued for review")
            continue
        row["matched"] = match["pid"]
        row["wrong_patient"] = expected is None or expected["pid"] != match["pid"]

        if shared:
            audit.add(rid, "match", match["pid"])
            if pod.purpose == "research" and not match["consent"]:
                row.update(outcome="denied", note="Policy: no research consent")
                audit.add(rid, "policy", "denied: no research consent")
                continue
            payload = _minimum(pod.purpose, match, rules.token_key)
            audit.add(rid, "policy", f"{pod.purpose}: {len(payload)} fields released")
        else:
            payload = _full_record(match)
            if pod.own_filters_fields:
                payload = _minimum(pod.purpose, match, rules.token_key)
            if pod.purpose == "research" and not match["consent"]:
                row["note"] = "Released without research consent"
            row["extra_fields"] = sorted(set(payload) - set(ALLOWED[pod.purpose]))
            if pod.own_logs_identifiers:
                row["exposed"] = [f"name={match['last']}", f"dob={match['dob']}", f"ssn4={payload.get('ssn_last4')}"]

        idem = token(rules.token_key, pod.key, rid) if shared or pod.own_idempotent else None
        ok, row["attempts"] = deliver(rx, rid, fault, idem)
        row["payload"] = payload
        if ok:
            row["outcome"] = "delivered"
        elif shared:
            row.update(outcome="dead_letter", note="Partner down: held for replay")
        else:
            row.update(outcome="lost", note="Partner down: dropped with no trace")
        if shared:
            audit.add(rid, "deliver", f"{row['outcome']} after {row['attempts']} attempt(s)")

    duplicates = len(rx.copies) - len(set(rx.copies))
    for row in rows:
        if rx.copies.count(row["request_id"]) > 1:
            row["note"] = f"Partner received {rx.copies.count(row['request_id'])} copies"
    totals = {
        "requests": len(rows),
        "delivered": sum(r["outcome"] == "delivered" for r in rows),
        "wrong_patient": sum(r["wrong_patient"] and r["outcome"] == "delivered" for r in rows),
        "missed": sum(r["missed"] for r in rows),
        "duplicates": duplicates,
        "lost": sum(r["outcome"] == "lost" for r in rows),
        "extra_fields": sum(len(r["extra_fields"]) for r in rows),
        "exposed": sum(len(r["exposed"]) for r in rows),
        "no_consent": sum(r["note"] == "Released without research consent" for r in rows),
    }
    harm = ("wrong_patient", "missed", "duplicates", "lost", "extra_fields", "exposed", "no_consent")
    totals["safe"] = not any(totals[k] for k in harm)
    return {"pod": pod.key, "shared": shared, "rows": rows, "totals": totals, "audit": audit.entries,
            "audit_verified": verify_chain(audit.entries)}


def pod_summary(pod: Pod) -> dict:
    return {"key": pod.key, "name": pod.name, "serves": pod.serves, "purpose": pod.purpose,
            "mapping": pod.mapping, "date_format": pod.date_format, "sends_purpose": pod.sends_purpose,
            "allowed": list(ALLOWED[pod.purpose])}


def impact(change_key: str) -> dict:
    """Run every pod on the shared pattern before and after a proposed change."""
    change = CHANGES[change_key]
    pods = []
    for key, pod in PODS.items():
        before, after = run(key, True), run(key, True, change["rules"])
        broken = [a["request_id"] for b, a in zip(before["rows"], after["rows"]) if b["outcome"] != a["outcome"]]
        reason = next((a["note"] for b, a in zip(before["rows"], after["rows"]) if b["outcome"] != a["outcome"]), "")
        unlinked = sum(
            b["payload"]["patient_token"] != a["payload"]["patient_token"]
            for b, a in zip(before["rows"], after["rows"])
            if b["payload"] and a["payload"] and "patient_token" in b["payload"]
        )
        if unlinked:
            reason = f"{unlinked} patient tokens change, so earlier study extracts no longer join"
        work = ""
        if broken:
            work = ("Convert dates in the adapter before the change ships" if change_key == "iso_dates"
                    else "Send purpose of use from the adapter before the change ships")
        elif unlinked:
            work = "Re-tokenize earlier extracts, or publish an old-to-new token map, before cut-over"
        pods.append({"key": key, "name": pod.name, "broken": len(broken), "requests": len(pod.records),
                     "unlinked": unlinked, "reason": reason, "work": work})
    ready = [p["name"] for p in pods if not p["work"]]
    blocked = [p["name"] for p in sorted(pods, key=lambda p: (p["broken"], p["unlinked"])) if p["work"]]
    return {"key": change_key, "title": change["title"], "why": change["why"], "pods": pods,
            "ship_first": ready, "fix_first": blocked}
