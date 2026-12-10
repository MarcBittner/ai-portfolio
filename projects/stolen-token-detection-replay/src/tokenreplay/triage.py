"""The model writes the triage note. Code owns the verdict and the action list and rejects a note that disagrees."""

import json

from . import engine, gateway

SYSTEM = ('You triage one security session. Reply with JSON only: {"verdict": "stolen token" or "benign network change", "cite": [event ids], '
          '"actions": [from the allowed list], "summary": "two short sentences"}')


def _rules_note(session, f):
    ev = engine.evidence(session)
    user = ev[0]["user"]
    if f["actions"]:
        text = f"The session of {user} moved to an unmanaged device after sign-in. Revoke it and undo what it created or read."
    else:
        text = f"The session of {user} changed network on a managed device. No action; keep the record."
    return {"verdict": f["verdict"], "cite": f["cite"], "actions": f["actions"], "summary": text}


def check(note, session):
    f = engine.facts(session)
    known = {e["id"] for e in engine.evidence(session)}
    cite = note.get("cite") if isinstance(note.get("cite"), list) else []
    actions = note.get("actions") if isinstance(note.get("actions"), list) else []
    cite, actions = [str(c) for c in cite], [str(a) for a in actions]
    return [
        {"check": "Verdict matches the evidence", "ok": note.get("verdict") == f["verdict"], "detail": f"code says: {f['verdict']}"},
        {"check": "Cites only events that exist", "ok": bool(cite) and set(cite) <= known, "detail": ", ".join(cite) or "no citation"},
        {"check": "Proposes only allowed actions", "ok": set(actions) <= set(f["actions"]), "detail": ", ".join(actions) or "none"},
        {"check": "Leaves nothing live", "ok": set(f["actions"]) <= set(actions), "detail": "needed: " + (", ".join(f["actions"]) or "none")},
    ]


def triage(session, use_model=True, visitor=""):
    f = engine.facts(session)
    why = "Rule-based note."
    if use_model and gateway.available():
        user = json.dumps({"allowed_actions": f["actions"] or [], "events": [{k: e[k] for k in ("id", "time", "log", "action", "network", "signin_network",
                                                                                              "device_managed", "target")} for e in engine.evidence(session)]})
        reply = gateway.chat(SYSTEM, user, max_tokens=200, visitor=visitor)
        if reply:
            note = gateway.json_obj(reply["text"]) or {}
            checks = check(note, session)
            if all(c["ok"] for c in checks):
                return {"note": note, "checks": checks, "source": f"model ({reply['label']}, tier {reply['tier']})", "rejected": None}
            return {"note": _rules_note(session, f), "checks": check(_rules_note(session, f), session), "source": "rules",
                    "rejected": {"by": reply["label"], "note": note or reply["text"][:300], "failed": [c["check"] for c in checks if not c["ok"]]}}
        why = "The model gateway did not answer, so this is the rule-based note."
    elif use_model:
        why = "No model gateway is configured, so this is the rule-based note."
    note = _rules_note(session, f)
    return {"note": note, "checks": check(note, session), "source": "rules", "rejected": None, "why": why}
