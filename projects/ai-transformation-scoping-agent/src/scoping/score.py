"""Rank candidate automations. Expected hours = manual hours * (1 - exception rate) * feasibility."""
from __future__ import annotations

from typing import Any

from .data import get_customer
from .extract import extract

W = {"data": .30, "rules": .25, "api": .20, "not_judgment": .15, "not_regulated": .10}
DEFAULT_EXC = 20.0


def score_process(p: dict[str, Any]) -> dict[str, Any]:
    f = extract(p["text"])
    perweek = f.get("per_week", {}).get("value", 0)
    minutes = f.get("minutes", {}).get("value", 0)
    exc = f.get("error_pct", {}).get("value", DEFAULT_EXC)
    hours = perweek * minutes / 60
    feas_parts = {
        "data": W["data"] * f["data"]["value"], "rules": W["rules"] * f["rules"]["value"], "api": W["api"] * f["api"]["value"],
        "not_judgment": W["not_judgment"] * (not f["judgment"]["value"]), "not_regulated": W["not_regulated"] * (not f["regulated"]["value"]),
    }
    feas = round(sum(feas_parts.values()), 2)
    exp = round(hours * (1 - exc / 100) * feas, 1)
    return {"id": p["id"], "name": p["name"], "sampled": p["sampled"], "facts": f, "hours_per_week": round(hours, 1),
            "exception_pct": exc, "feasibility": feas, "feasibility_parts": {k: round(v, 2) for k, v in feas_parts.items()},
            "expected_hours": exp}


def rank(cid: str) -> dict[str, Any]:
    c = get_customer(cid)
    rows = sorted((score_process(p) for p in c["processes"]), key=lambda r: -r["expected_hours"])
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    biggest = max(rows, key=lambda r: r["hours_per_week"])
    return {"ranked": rows, "pick": rows[0]["id"], "most_hours_pick": biggest["id"],
            "pick_differs": rows[0]["id"] != biggest["id"]}


def risks(cid: str) -> list[dict[str, Any]]:
    c = get_customer(cid)
    out: list[dict[str, Any]] = []
    top = rank(cid)["ranked"][0]
    for r in rank(cid)["ranked"]:
        f = r["facts"]
        tag = "top candidate" if r["id"] == top["id"] else r["name"]
        if f["regulated"]["value"]:
            out.append({"severity": "high" if r["id"] == top["id"] else "medium",
                        "text": f"{tag}: regulated data, needs a privacy review before any real record reaches a model",
                        "sources": [f["regulated"]["evidence"]]})
        if not f["api"]["value"]:
            out.append({"severity": "medium", "text": f"{tag}: no API, so the result needs a person or a screen-driving step to land",
                        "sources": [f["api"]["evidence"] or r["name"] + " write-up"]})
        if not f["data"]["value"]:
            out.append({"severity": "medium", "text": f"{tag}: no labelled history, so no eval can be built yet",
                        "sources": [f["data"]["evidence"] or r["name"] + " write-up"]})
        if f["judgment"]["value"]:
            out.append({"severity": "medium", "text": f"{tag}: the answer depends on judgement; keep a person in the decision",
                        "sources": [f["judgment"]["evidence"]]})
        if r["id"] == top["id"] and r["exception_pct"] >= 15:
            out.append({"severity": "medium", "text": f"{tag}: {r['exception_pct']:g}% exceptions today; measure them again after go-live",
                        "sources": [f["error_pct"]["evidence"]]})
    for n in c["notes"]:
        low = n["text"].lower()
        if "must always" in low or "may leave" in low or "never a queue" in low:
            out.append({"severity": "high", "text": "Stakeholder constraint: " + n["text"].split(": ", 1)[1], "sources": [f"note {n['id']}"]})
        if "went live" in low or "got worse" in low:
            out.append({"severity": "high", "text": "A recent change in the input channel may not be in the history yet; test on the newest messages",
                        "sources": [f"note {n['id']}"]})
    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(out, key=lambda r: order[r["severity"]])


def tasks(cid: str) -> list[dict[str, str]]:
    top = rank(cid)["ranked"][0]
    return [
        {"title": f"Agree the success number for {top['name'].lower()} with the sponsor", "owner": "engagement lead"},
        {"title": "Run the export and confirm the sample is the newest, all channels", "owner": "client IT"},
        {"title": "Review the prototype's abstain cases with the people who do the work", "owner": "client operations"},
        {"title": "Decide go-live routing and the human review rate", "owner": "client operations"},
        {"title": "Write the playbook page and hand the eval to the client", "owner": "engagement lead"},
    ]
