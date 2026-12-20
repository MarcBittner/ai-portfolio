from __future__ import annotations

from .data import ENGINEERS, SITES
from .score import score


def effort_weeks(f: dict) -> float:
    return round(1 + (0 if f["data_source_digital"] else 1.5) + 0.5 * len(f["systems"]), 1)


def gates(f: dict) -> list[str]:
    g = ["code review by a second engineer", "rollback written down", "user guide and a 15-minute site walkthrough"]
    if any(s in f["systems"] for s in ("MES", "ERP", "PLC", "SCADA", "CMMS")):
        g.append("change-control sign-off from the system owner")
    g.append("success metric and baseline recorded before go-live")
    return g


def classify(f: dict) -> str:
    if f["scope"] == "whole-plant":
        return "split_first"
    if f["loss"] is None:
        return "not_a_digital_opportunity"
    if f["hours_per_week"] is None:
        return "needs_baseline"
    return "rank"


def build(items: list[dict], extracted: dict[str, dict]) -> dict:
    ranked, other = [], []
    for it in items:
        f = extracted[it["id"]]
        kind = classify(f)
        row = {"id": it["id"], "site": it["site"], "text": it["text"], "fields": f, "kind": kind}
        if kind == "rank":
            row["score"] = score(f)
            row["effort_weeks"] = effort_weeks(f)
            row["gates"] = gates(f)
            ranked.append(row)
        else:
            row["note"] = {
                "not_a_digital_opportunity": "No loss type found. Not a digital solution opportunity; route to the site manager.",
                "split_first": "Whole-plant scope. Split into one process per work item before any engineer is assigned.",
                "needs_baseline": "No hours or scrap figure. Ask the site to measure one week before ranking.",
            }[kind]
            other.append(row)
    ranked.sort(key=lambda r: (-r["score"]["priority"], r["id"]))
    return {"ranked": allocate(ranked), "other": other, "capacity": [dict(e) for e in ENGINEERS]}


def allocate(ranked: list[dict]) -> list[dict]:
    free = {e["name"]: float(e["weeks_free"]) for e in ENGINEERS}
    for r in ranked:
        cands = [e for e in ENGINEERS if r["fields"]["loss"] in e["skills"] and free[e["name"]] >= r["effort_weeks"]]
        cands.sort(key=lambda e: (e["site"] != r["site"], -free[e["name"]]))
        if not cands:
            r["assignment"] = {"engineer": None, "why": "No engineer has both the skill and the free weeks. Hire or defer."}
            continue
        e = cands[0]
        free[e["name"]] -= r["effort_weeks"]
        travel = e["site"] != r["site"]
        r["assignment"] = {
            "engineer": e["name"],
            "home_site": SITES[e["site"]].split(" (")[0],
            "travel": travel,
            "why": ("embedded at the same site" if not travel else "skill match, but travels to the site (counts against the 25% travel budget)")
            + f"; {free[e['name']]:.1f} weeks left",
        }
    return ranked
