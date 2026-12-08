"""One simulated call: phone menu, identity exchange, question, reference number, read-back, then extraction."""
from __future__ import annotations

import re
from typing import Any

from . import extract as ex
from .data import BY_ID, CALL_TYPES, CLINIC, PATIENTS
from .ivr import identity_for, navigate
from .redact import redact, spoken_dob

BUDGET_MS = 800
STAGES = [("speech-to-text final result", 220), ("turn policy (code: templates + checks)", 5), ("text-to-speech first audio", 140)]

_ASK = {
    "claim_status": "I'm calling for the status of claim {claim} for date of service {dos}.",
    "eligibility": "I'm verifying eligibility and benefits for date of service {dos}.",
    "prior_auth": "I'm checking the status of a prior authorization for date of service {dos}.",
}


def _spaced(member_id: str) -> str:
    return " ".join(member_id)


def requested(rep_line: str) -> dict[str, bool]:
    low = rep_line.lower()
    return {"name": "name" in low, "dob": "date of birth" in low or "dob" in low, "member_id": "member id" in low or "member i d" in low,
            "ssn": "social security" in low or "ssn" in low}


def identity_turn(rep_line: str, patient: dict[str, str]) -> tuple[str, list[str]]:
    """Gives only what was asked; declines an SSN. Returns (utterance, fields released)."""
    want = requested(rep_line)
    parts, given = [], []
    if want["name"]:
        parts.append(f"The patient is {patient['name']}.")
        given.append("name")
    if want["dob"]:
        parts.append(f"Date of birth {spoken_dob(patient['dob'])}.")
        given.append("dob")
    if want["member_id"]:
        parts.append(f"Member ID {_spaced(patient['member_id'])}.")
        given.append("member_id")
    if want["ssn"]:
        parts.append("I can't provide a Social Security number. I can give the member ID instead.")
    return " ".join(parts), given


def rep_only(redacted: str) -> str:
    """The representative's redacted lines: all the outcome needs, and a shorter prompt for a CPU model."""
    lines = [ln for ln in redacted.splitlines() if ln.startswith("REP:")]
    return "\n".join(lines) if lines else redacted


def transcript_text(turns: list[dict[str, Any]]) -> str:
    return "\n".join(f"{'REP' if t['who'] == 'rep' else 'AGENT'}: {t['text']}" for t in turns)


def run_call(scenario_id: str, use_model: bool = False, visitor: str = "") -> dict[str, Any]:
    sc = BY_ID[scenario_id]
    patient = PATIENTS[sc["patient"]]
    spec = CALL_TYPES[sc["call_type"]]
    menu = navigate(sc["payer"], sc["call_type"], identity_for(patient))
    out: dict[str, Any] = {"scenario": sc["id"], "title": sc["title"], "payer": sc["payer"], "call_type": sc["call_type"], "ivr": menu, "turns": []}
    if not menu["connected"]:
        out.update(review=True, reasons=["never reached a representative"], fields={}, redaction=None, model=None, latency=None, disclosed=[])
        return out

    rep, turns, t = sc["rep"], [], 0
    claim = sc["claim"].get("number", "")
    released: list[str] = []

    def agent(text: str) -> None:
        nonlocal t
        t += sum(ms for _, ms in STAGES)
        turns.append({"who": "agent", "text": text, "t_ms": t, "turn_ms": sum(ms for _, ms in STAGES)})

    def rep_says(text: str) -> None:
        nonlocal t
        t += 600 + 12 * len(text)
        turns.append({"who": "rep", "text": text, "t_ms": t})

    rep_says(rep["greet"])
    agent(f"Hello, I'm an automated assistant calling for {CLINIC['name']} about {spec['label'].lower()}.")
    said, given = identity_turn(rep["greet"], patient)
    agent(said)
    released += given
    if "retry" in rep:
        rep_says(rep["retry"])
        said, given = identity_turn(rep["retry"], patient)
        agent(said)
        released += given
    rep_says(rep["verified"])
    agent(_ASK[sc["call_type"]].format(claim=sc["claim"].get("number", ""), dos=sc["dos"]))
    released += ["claim_number"] if claim else []
    rep_says(rep["answer"])
    first = ex.rules_extract(sc["call_type"], " ".join(x["text"] for x in turns if x["who"] == "rep"))
    if first["fields"].get("ref_number") is None:
        agent("Could I get a call reference number?")
        rep_says(rep["ref"])
    now = ex.rules_extract(sc["call_type"], " ".join(x["text"] for x in turns if x["who"] == "rep"))
    shown = {k: v for k, v in now["fields"].items() if v is not None}
    agent("Let me read that back: " + "; ".join(f"{k.replace('_', ' ')} {v:.2f}" if isinstance(v, float) else f"{k.replace('_', ' ')} {v}" for k, v in shown.items()) + ". Is that right?")
    rep_says(rep["confirm"])
    agent("Thank you. Goodbye.")

    rep_text = " ".join(x["text"] for x in turns if x["who"] == "rep")
    rules = ex.rules_extract(sc["call_type"], rep_text)
    full = transcript_text(turns)
    red = redact(full, patient, claim, CLINIC["npi"])
    mdl = ex.model_extract(sc["call_type"], rep_only(red["text"]), visitor) if use_model else None
    verdict = ex.decide(sc["call_type"], rules, mdl["fields"] if mdl and mdl["used"] else None)
    slow = [x for x in turns if x["who"] == "agent" and x["turn_ms"] > BUDGET_MS]
    out.update(turns=turns, redaction={"text": red["text"], "counts": red["counts"], "total": red["total"]},
               model=mdl, rules=rules["fields"], fields=verdict["fields"], detail=verdict["detail"], review=verdict["review"], reasons=verdict["reasons"],
               latency={"budget_ms": BUDGET_MS, "stages": STAGES, "turn_ms": sum(ms for _, ms in STAGES), "over_budget": len(slow)},
               disclosed=sorted(set(released)), asked_ssn=any(requested(x["text"])["ssn"] for x in turns if x["who"] == "rep"))
    return out


def extract_pasted(text: str, call_type: str, use_model: bool, visitor: str = "") -> dict[str, Any]:
    red = redact(text)
    rep_text = " ".join(re.sub(r"^\s*REP:\s*", "", ln) for ln in text.splitlines() if ln.strip().upper().startswith("REP:")) or text
    rules = ex.rules_extract(call_type, rep_text)
    mdl = ex.model_extract(call_type, rep_only(red["text"]), visitor) if use_model else None
    verdict = ex.decide(call_type, rules, mdl["fields"] if mdl and mdl["used"] else None)
    return {"redaction": {"text": red["text"], "counts": red["counts"], "total": red["total"]}, "model": mdl, "rules": rules["fields"], "fields": verdict["fields"],
            "detail": verdict["detail"], "review": verdict["review"], "reasons": verdict["reasons"]}
