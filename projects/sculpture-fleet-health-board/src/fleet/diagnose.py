"""A model proposes which layer failed; the telemetry rules accept or reject it."""

import json
import re

from . import domain, llm

SYSTEM = (
    "You troubleshoot kinetic sculptures driven by Linux controllers. Pick the one layer that failed:\n"
    "client_network = every controller at a site went quiet together and certificates are still valid\n"
    "certificate = the log says a certificate has expired\n"
    "bus = several motors went silent together, with checksum errors\n"
    "motor = exactly one motor stalls and its neighbours answer\n"
    "controller = the Linux machine itself: disk full, restarts, heat\n"
    "data_feed = the upstream data is old or its API fails while motors answer\n"
    'Reply with JSON only: {"layer": "...", "evidence": ["E1"], "recommendation": "one short sentence saying what to do, not a question"}'
)


def prompt(cid: str) -> str:
    c = domain.BY_ID[cid]
    lines = "\n".join(f"{e['id']}: {e['text']}" for e in domain.evidence(cid))
    return f"Controller {cid} at {c['site_name']}.\n{lines}"


def parse(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        return {"layer": str(d["layer"]).strip().lower(), "evidence": [str(x) for x in d["evidence"]], "recommendation": str(d["recommendation"]).strip()[:400]}
    except (ValueError, KeyError, TypeError):
        return None


def check(cid: str, answer: dict) -> list[dict]:
    expected = domain.rule_layer(domain.BY_ID[cid])
    known = {e["id"] for e in domain.evidence(cid)}
    cited = answer["evidence"]
    rec = answer["recommendation"]
    return [
        {"rule": "The layer agrees with the telemetry", "ok": answer["layer"] == expected},
        {"rule": "Every cited log line exists", "ok": bool(cited) and set(cited) <= known},
        {"rule": "Ends in a recommendation, not a question", "ok": len(rec) >= 20 and "?" not in rec},
    ]


def rule_answer(cid: str) -> dict:
    layer = domain.rule_layer(domain.BY_ID[cid])
    return {"layer": layer, "evidence": [e["id"] for e in domain.evidence(cid)], "recommendation": domain.ADVICE[layer]}


def diagnose(cid: str, use_model: bool = True, visitor: str = "") -> dict:
    rejected, note = None, ""
    reply = llm.chat(SYSTEM, prompt(cid), visitor=visitor) if use_model else None
    if reply:
        answer = parse(reply["text"])
        if answer is None:
            note = "The model's reply could not be read, so the built-in rules answered."
        else:
            checks = check(cid, answer)
            if all(c["ok"] for c in checks):
                return {"controller": cid, "source": "model", "label": reply["label"], "answer": answer, "checks": checks, "rejected": None, "note": ""}
            rejected = {"label": reply["label"], "answer": answer, "failed": [c["rule"] for c in checks if not c["ok"]]}
            note = "The model's answer failed a check, so the built-in rules answered."
    elif use_model:
        note = "No model answered, so the built-in rules answered."
    answer = rule_answer(cid)
    return {"controller": cid, "source": "rules", "label": "built-in rules", "answer": answer, "checks": check(cid, answer), "rejected": rejected, "note": note}
