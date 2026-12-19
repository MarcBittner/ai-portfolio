"""Jurisdiction scoring from extracted signals. Heuristic weights, deliberately readable: every point of the
score and every month of the estimate is traceable to a signal id and its source sentence."""
from __future__ import annotations

from datetime import date

BASE = {"data_center": 55, "solar": 55, "industrial": 55}
BASE_MONTHS = {"data_center": 9.0, "solar": 12.0, "industrial": 8.0}


def _d(s: str) -> date:
    y, m, d = (int(x) for x in s.split("-"))
    return date(y, m, d)


def months_between(a: str, b: str) -> float:
    return round((_d(b) - _d(a)).days / 30.4, 1)


def applies(sig_use: str | None, project: str) -> bool:
    if sig_use is None:
        return False
    if project == "data_center":
        return sig_use == "data_center"
    if project == "industrial":
        return sig_use in ("industrial", "data_center")
    return sig_use == project


def moratorium_state(signals: list[dict], project: str, as_of: str) -> dict | None:
    evs = sorted((s for s in signals if s["type"].startswith("moratorium") and applies(s["use"], project)),
                 key=lambda s: (s["date"], s["id"]))
    if not evs:
        return None
    cur = None
    for s in evs:
        if s["type"] == "moratorium_lifted":
            cur = {"active": False, "until": None, "sig": s["id"], "lifted": True}
        else:
            cur = {"active": bool(s["attrs"].get("until")) and s["attrs"]["until"] >= as_of,
                   "until": s["attrs"].get("until"), "sig": s["id"], "lifted": False}
    return cur


def score(signals: list[dict], project: str, as_of: str) -> dict:
    """signals: only those for one jurisdiction, dated on or before as_of."""
    parts: list[dict] = []
    months = BASE_MONTHS[project]
    month_parts: list[dict] = []

    def add(label, pts, sig, mo=0.0, mo_label=None):
        parts.append({"label": label, "points": pts, "signal": sig["id"] if sig else None})
        if mo:
            month_parts.append({"label": mo_label or label, "months": mo, "signal": sig["id"] if sig else None})

    mor = moratorium_state(signals, project, as_of)
    if mor:
        sig = next(s for s in signals if s["id"] == mor["sig"])
        if mor["active"]:
            left = months_between(as_of, mor["until"])
            pts = -25 if left <= 2 else -40
            add(f"Moratorium in force until {mor['until']}", pts, sig, left, f"Wait out the moratorium ({left} months left)")
        elif mor["lifted"]:
            add("Moratorium lifted", 8, sig)

    votes = sorted((s for s in signals if s["type"] == "vote" and applies(s["use"], project)
                    and s["attrs"].get("subject") == "project"), key=lambda s: (s["date"], s["id"]))
    if votes:
        v = votes[-1]
        r = v["attrs"]["result"]
        n = f"{v['attrs']['for']}-{v['attrs']['against']}" if v["attrs"]["for"] is not None else "no count"
        if r == "approved":
            add(f"Latest vote approved ({n})", 12, v, -1.0, "Favourable latest vote")
        elif r == "denied":
            add(f"Latest vote denied ({n})", -25, v, 4.0, "Appeal or re-application after a denial")
        else:
            add("Latest vote tabled", -3, v)

    for s in signals:
        t, a = s["type"], s["attrs"]
        if t == "incentive" and applies(s["use"], project):
            add(f"Tax abatement {a['percent']}% over {a['years']} years", 10 if a["percent"] >= 50 else 6, s)
        elif t == "power_capacity" and project == "data_center":
            add(f"{a['mw']} MW of utility capacity confirmed", 10 if a["mw"] >= 200 else 4, s)
        elif t == "water_constraint" and applies(s["use"], project):
            add("Water supply constraint on record", -15, s, 2.0, "Water-supply studies and mitigation")
        elif t == "water_mitigation" and applies(s["use"], project):
            add(f"Applicant proposes low-water design ({a['gpd']:,} gal/day)", 5, s)
        elif t == "noise_limit" and project in ("data_center", "industrial"):
            add(f"Noise limit {a['db']} dB at the property line", -8 if project == "data_center" else -5, s)
        elif t == "setback" and project == "solar":
            add(f"Solar setback {a['feet']} ft from dwellings", -4, s)
        elif t == "queue_delay" and project == "solar":
            add(f"Interconnection queue averages {a['months']} months", -12, s, a["months"] * 0.5,
                "Interconnection queue (half counted: studies run in parallel)")
        elif t == "queue_delay" and project == "data_center":
            add(f"Interconnection queue averages {a['months']} months", -4, s)
        elif t == "opposition" and applies(s["use"], project):
            pts = -10 if a["signatures"] >= 1000 else -6
            add(f"Organised opposition ({a['signatures']:,} signatures)", pts, s, 2.0, "Contested hearings and conditions")

    total = max(5, min(95, BASE[project] + sum(p["points"] for p in parts)))
    est = max(3.0, round(months + sum(m["months"] for m in month_parts), 1))
    return {"score": total, "base": BASE[project], "parts": parts, "months": est,
            "base_months": BASE_MONTHS[project], "month_parts": month_parts,
            "moratorium": mor}


def band(sc: int) -> str:
    return "favourable" if sc >= 65 else "watch" if sc >= 45 else "hard"
