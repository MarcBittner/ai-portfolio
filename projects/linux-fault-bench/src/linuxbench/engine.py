"""The visitor's actions are replayed from the start on every call, so the server keeps nothing."""
from __future__ import annotations

from .cases import CASES


def catalog() -> dict:
    return {
        key: {
            "title": c["title"],
            "report": c["report"],
            "commands": {k: v[0] for k, v in c["commands"].items()},
            "fixes": {k: v[0] for k, v in c["fixes"].items()},
        }
        for key, c in CASES.items()
    }


def replay(case: str, actions: list[dict]) -> dict:
    if case not in CASES:
        raise ValueError("unknown case")
    c = CASES[case]
    broken, proven, verified, note = True, False, False, None
    log, evidence, dead_ends = [], {}, 0

    def add(title: str, text: str, kind: str = "ok") -> None:
        log.append({"title": title, "text": text, "kind": kind})

    for action in actions:
        kind, ident = action.get("type"), action.get("id")
        if kind == "run" and ident in c["commands"]:
            command, bad, good = c["commands"][ident]
            output = bad if broken else good
            add("$ " + command, output, "term")
            if broken:
                evidence[command] = output
                proven = proven or ident in c["proof"]
        elif kind == "fix" and ident in c["fixes"]:
            label, outcome = c["fixes"][ident]
            if outcome.startswith("!"):
                add(label, outcome[1:], "refused")
                continue
            verified = False
            if ident == c["right"]:
                broken = False
                add(label, "Done. Not proven until the checks pass.")
            else:
                dead_ends += 1
                add(label, outcome, "fail")
        elif kind == "verify":
            verified = not broken
            mark = "PASS  " if verified else "FAIL  "
            add("Checks " + ("passed" if verified else "failed"), "\n".join(mark + x for x in c["checks"]), "ok" if verified else "fail")
        elif kind == "close":
            if not verified:
                add("Not closed", "No passing check since the last change.", "refused")
            elif not proven:
                add("Not closed", "It works now, but nothing you read shows why it failed. Restart the case and find the cause, or it will come back.", "refused")
            else:
                note = {
                    "title": c["title"],
                    "cause": c["cause"],
                    "evidence": [f"$ {k}\n{v}" for k, v in evidence.items()],
                    "fix": c["fix"],
                    "dead_ends": dead_ends,
                    "prevent": c["prevent"],
                    "script": c["script"],
                }
                add("Incident closed", "Cause shown, fix made, checks passed.")
        else:
            raise ValueError("unknown action")
    return {"log": log, "note": note}
