"""Schema change gate: classify each change, name the partners it hits, pick a release path."""

from __future__ import annotations

import copy

from .data import PARTNERS, SCHEMA

PRESETS = {
    "add_optional": "Add an optional request field `referral_code`",
    "rename": "Rename response field `total_cents` to `amount_cents`",
    "require": "Make request field `expedite` required",
    "new_status": "Add response status `pending_state_review`",
    "add_response": "Add response field `state_filing_number`",
}


def preset(name: str) -> dict:
    s = copy.deepcopy(SCHEMA)
    if name == "add_optional":
        s["request"]["referral_code"] = {"type": "string", "required": False}
    elif name == "rename":
        s["response"]["amount_cents"] = s["response"].pop("total_cents")
    elif name == "require":
        s["request"]["expedite"]["required"] = True
    elif name == "new_status":
        s["response"]["status"]["type"].append("pending_state_review")
    elif name == "add_response":
        s["response"]["state_filing_number"] = {"type": "string"}
    else:
        raise ValueError(f"unknown preset {name}")
    return s


def diff(old: dict, new: dict) -> list[dict]:
    changes = []

    def add(side, field, what, breaking, why):
        changes.append({"side": side, "field": field, "change": what, "breaking": breaking, "why": why})

    for side in ("request", "response"):
        a, b = old.get(side, {}), new.get(side, {})
        for f in sorted(set(a) | set(b)):
            if f not in b:
                add(side, f, "removed", True, "callers that send or read it will fail")
            elif f not in a:
                required = side == "request" and b[f].get("required", False)
                add(side, f, "added", required,
                    "existing callers do not send it" if required else "existing callers are unaffected")
            else:
                ta, tb = a[f]["type"], b[f]["type"]
                if ta != tb:
                    if isinstance(ta, list) and isinstance(tb, list):
                        gone, new_vals = set(ta) - set(tb), set(tb) - set(ta)
                        if side == "request":
                            add(side, f, "enum changed", bool(gone),
                                "a value callers send is rejected" if gone else "more input accepted")
                        else:
                            add(side, f, "enum changed", bool(new_vals),
                                "strict readers cannot parse a new value" if new_vals else "fewer values returned")
                    else:
                        add(side, f, "type changed", True, "parsers written for the old type fail")
                if side == "request" and a[f].get("required") != b[f].get("required"):
                    now = bool(b[f].get("required"))
                    add(side, f, "now required" if now else "now optional", now,
                        "callers that omit it get 422" if now else "more input accepted")
    return changes


def assess(new: dict, old: dict = SCHEMA) -> dict:
    changes = diff(old, new)
    for c in changes:
        hit = []
        for p in PARTNERS.values():
            if c["side"] == "response":
                uses = c["field"] in p["reads"]
            else:
                writes = "orders:write" in p["scopes"]
                uses = writes and (c["field"] in p["sends"] or c["change"] in ("added", "now required"))
                if c["change"] == "now required" and c["field"] in p["sends"]:
                    uses = False
            if uses and c["breaking"]:
                hit.append(p["name"])
        c["partners_hit"] = hit
    breaking = [c for c in changes if c["breaking"]]
    hit = sorted({n for c in breaking for n in c["partners_hit"]})
    if not changes:
        verdict, plan = "no change", []
    elif not breaking:
        verdict = "ship in 2026-06-01"
        plan = ["Additive only: release behind the current version", "Add to the changelog",
                "Run partner contract tests before deploy"]
    else:
        verdict = "new version 2026-12-01 required"
        plan = ["Publish 2026-12-01 beside 2026-06-01; pinned partners see no change",
                "Notify affected partners with a migration note",
                "Deprecate 2026-06-01 no sooner than 2027-06-01 (6 months)",
                "Block deploy of this change onto the old version"]
    return {"changes": changes, "breaking": len(breaking), "partners_hit": hit,
            "verdict": verdict, "plan": plan}
