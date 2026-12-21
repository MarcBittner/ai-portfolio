from __future__ import annotations

import math
from dataclasses import dataclass

from .plan import Plan

AMBER_GAP = 10
RED_GAP = 25
BANDS = [(80, "go"), (55, "go with conditions"), (0, "not ready")]


@dataclass
class Update:
    pct: int
    blocked: bool
    note: str


def parse_updates(text: str, plan: Plan) -> tuple[dict[str, Update], list[str]]:
    out: dict[str, Update] = {}
    errors: list[str] = []
    for n, raw in enumerate(text.splitlines(), 1):
        row = raw.strip()
        if not row or row.startswith("#"):
            continue
        c = [x.strip() for x in row.split("|")]
        if len(c) != 4 or not c[1].isdigit() or int(c[1]) > 100 or c[2].lower() not in ("yes", "no"):
            errors.append(f"line {n}: expected 'id | percent 0-100 | yes/no | note'")
            continue
        if plan.get(c[0]) is None:
            errors.append(f"line {n}: {c[0]} is not a milestone in the plan")
            continue
        out[c[0]] = Update(int(c[1]), c[2].lower() == "yes", c[3])
    return out, errors


def expected_pct(start: int, end: int, week: int) -> int:
    if week <= start:
        return 0
    if week >= end:
        return 100
    return round(100 * (week - start) / (end - start))


def _forecast(plan: Plan, upd: dict[str, Update], week: int) -> dict[str, tuple[int, int]]:
    proj: dict[str, tuple[int, int]] = {}
    for m in sorted(plan.milestones, key=lambda x: x.start):
        u = upd.get(m.id, Update(0, False, ""))
        pred_end = max((proj[d][1] for d in m.after if d in proj), default=0)
        if u.pct >= 100:
            proj[m.id] = (m.start, min(m.end, week))
            continue
        begun = u.pct > 0
        if begun:
            elapsed = max(week - m.start, 1)
            rate = max((u.pct / 100 * m.weeks) / elapsed, 0.25)
            end = week + math.ceil(m.weeks * (100 - u.pct) / 100 / rate)
            start = m.start
        else:
            start = max(m.start, pred_end, week if m.start < week else 0)
            end = start + m.weeks
        end = max(end, pred_end + (1 if u.pct < 100 else 0))
        proj[m.id] = (start, end)
    return proj


def assess(plan: Plan, updates_text: str, week: int) -> dict:
    upd, errors = parse_updates(updates_text, plan)
    proj = _forecast(plan, upd, week)
    rows, risks, decisions = [], [], []
    penalty = 0
    reasons: list[dict] = []
    slipping = {m.id for m in plan.milestones if proj[m.id][1] > m.end and upd.get(m.id, Update(0, False, "")).pct < 100}
    for m in plan.milestones:
        u = upd.get(m.id)
        pct = u.pct if u else 0
        exp = expected_pct(m.start, m.end, week)
        gap = exp - pct
        waiting_on = [d for d in m.after if d in slipping]
        if pct >= 100:
            health = "done"
        elif u and u.blocked:
            health = "red"
        elif gap >= RED_GAP:
            health = "red"
        elif gap >= AMBER_GAP or waiting_on:
            health = "amber"
        else:
            health = "green"
        if not u and week > m.start:
            risks.append({"milestone": m.id, "text": f"{m.id} should have started in week {m.start + 1} and has no update",
                          "source": "no update received"})
            reasons.append({"why": f"{m.id}: no update", "points": -5})
            penalty += 5
        if health == "red":
            penalty += 15
            reasons.append({"why": f"{m.id} red ({'blocked' if u and u.blocked else f'{gap} points behind plan'})", "points": -15})
        elif health == "amber":
            penalty += 5
            reasons.append({"why": f"{m.id} amber", "points": -5})
        if u and u.blocked:
            penalty += 10
            reasons.append({"why": f"{m.id} blocked: {u.note}", "points": -10})
            risks.append({"milestone": m.id, "text": f"{m.id} {m.name} is blocked: {u.note}", "source": f"update for {m.id}"})
            decisions.append({"owner": m.owner, "milestone": m.id,
                              "decision": f"Unblock {m.id}: {u.note}", "needed_by_week": week + 1})
        if waiting_on and health != "done":
            risks.append({"milestone": m.id, "text": f"{m.id} cannot start on time: waits on {', '.join(waiting_on)}",
                          "source": f"dependency on {', '.join(waiting_on)}"})
        if gap >= RED_GAP and not (u and u.blocked):
            risks.append({"milestone": m.id, "text": f"{m.id} {m.name} is {gap} points behind plan ({pct}% vs {exp}% expected)",
                          "source": f"update for {m.id}"})
            decisions.append({"owner": m.owner, "milestone": m.id,
                              "decision": f"Add resource or cut scope on {m.id}", "needed_by_week": week + 1})
        rows.append({"id": m.id, "name": m.name, "owner": m.owner, "critical": m.critical, "pct": pct, "expected": exp,
                     "health": health, "note": u.note if u else "", "planned_end": m.end, "forecast_end": proj[m.id][1]})
    forecast_launch = max(e for _, e in proj.values()) if proj else 0
    slip = max(forecast_launch - plan.launch_week, 0)
    if slip:
        penalty += 4 * slip
        reasons.append({"why": f"forecast launch slips {slip} week(s)", "points": -4 * slip})
        decisions.append({"owner": "Executive sponsor", "milestone": "launch",
                          "decision": f"Accept launch in week {forecast_launch} or add scope cut / resource", "needed_by_week": week + 1})
    score = max(100 - penalty, 0)
    band = next(name for floor, name in BANDS if score >= floor)
    return {
        "week": week, "errors": errors, "milestones": rows, "risks": risks, "decisions": decisions,
        "planned_launch_week": plan.launch_week, "forecast_launch_week": forecast_launch, "slip_weeks": slip,
        "confidence": {"score": score, "band": band, "reasons": reasons},
    }


def narrative(a: dict, lang: str = "en") -> str:
    c = a["confidence"]
    reds = [m for m in a["milestones"] if m["health"] == "red"]
    ambers = [m for m in a["milestones"] if m["health"] == "amber"]
    done = [m for m in a["milestones"] if m["health"] == "done"]
    band_es = {"go": "listo para lanzar", "go with conditions": "lanzar con condiciones", "not ready": "no está listo"}
    if lang == "es":
        lines = [
            f"Revisión de entrega, semana {a['week']}",
            f"Confianza de lanzamiento: {c['score']}/100 ({band_es[c['band']]}).",
            f"Lanzamiento previsto: semana {a['forecast_launch_week']} (plan: semana {a['planned_launch_week']}"
            + (f", retraso de {a['slip_weeks']} semana(s))." if a["slip_weeks"] else ")."),
            f"Completados: {len(done)}. En rojo: {len(reds)}. En ámbar: {len(ambers)}.",
        ]
        lines += [f"Riesgo: {r['text']} (fuente: {r['source']})" for r in a["risks"]]
        lines += [f"Decisión necesaria de {d['owner']} antes de la semana {d['needed_by_week']}: {d['decision']}" for d in a["decisions"]]
    else:
        lines = [
            f"Delivery review, week {a['week']}",
            f"Launch confidence: {c['score']}/100 ({c['band']}).",
            f"Forecast launch: week {a['forecast_launch_week']} (plan: week {a['planned_launch_week']}"
            + (f", {a['slip_weeks']} week(s) late)." if a["slip_weeks"] else ")."),
            f"Done: {len(done)}. Red: {len(reds)}. Amber: {len(ambers)}.",
        ]
        lines += [f"Risk: {r['text']} (source: {r['source']})" for r in a["risks"]]
        lines += [f"Decision needed from {d['owner']} by week {d['needed_by_week']}: {d['decision']}" for d in a["decisions"]]
    return "\n".join(lines)
