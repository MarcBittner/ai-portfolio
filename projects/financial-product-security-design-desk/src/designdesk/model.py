import math

from .data import INITIATIVES, THREATS

STREAMS = 2
FRAUD_GRID = (0.5, 1.0, 2.0, 3.0, 4.0)


def get(initiative_id):
    if initiative_id not in INITIATIVES:
        raise KeyError(initiative_id)
    return INITIATIVES[initiative_id]


def build_weeks(controls):
    weeks = [c["weeks"] for c in controls]
    return max(max(weeks), math.ceil(sum(weeks) / STREAMS)) if weeks else 0


def evaluate_option(ini, option_id, volume_x=1.0, fraud_x=1.0, deadline=None):
    opt = ini["options"][option_id]
    controls = [ini["controls"][c] for c in opt["controls"]]
    volume = ini["annual_volume_usd"] * volume_x
    revenue = ini["annual_revenue_usd"] * volume_x
    deadline = ini["deadline_weeks"] if deadline is None else deadline
    residual, unmitigated = {}, {}
    for t, bps in ini["exposure_bps"].items():
        raw = volume * bps / 10_000 * fraud_x
        left = raw
        for c in controls:
            left *= 1 - c["effect"].get(t, 0.0)
        unmitigated[t], residual[t] = round(raw), round(left)
    loss = sum(residual.values())
    friction = round(sum(c["share"] * c["abandon"] * revenue for c in controls))
    run = sum(c["run_usd"] for c in controls)
    weeks = build_weeks(controls)
    return {
        "id": option_id,
        "name": opt["name"],
        "controls": [{"id": cid, "name": ini["controls"][cid]["name"], "step": ini["controls"][cid]["step"],
                      "reg": ini["controls"][cid]["reg"], "weeks": ini["controls"][cid]["weeks"]}
                     for cid in opt["controls"]],
        "residual_loss": loss,
        "friction_cost": friction,
        "run_cost": run,
        "total_cost": loss + friction + run,
        "build_weeks": weeks,
        "feasible": weeks <= deadline,
        "within_appetite": loss <= ini["appetite_usd"],
        "residual_by_threat": residual,
        "unmitigated_by_threat": unmitigated,
    }


def recommend(options):
    ok = [o for o in options if o["feasible"]]
    return min(ok, key=lambda o: o["total_cost"])["id"] if ok else None


def analyze(initiative_id, volume_x=1.0, fraud_x=1.0, deadline=None):
    ini = get(initiative_id)
    options = [evaluate_option(ini, oid, volume_x, fraud_x, deadline) for oid in ini["options"]]
    rec = recommend(options)
    sensitivity = []
    for fx in FRAUD_GRID:
        rows = [evaluate_option(ini, oid, volume_x, fx, deadline) for oid in ini["options"]]
        sensitivity.append({"fraud_x": fx, "recommended": recommend(rows),
                            "totals": {o["id"]: o["total_cost"] for o in rows}})
    steps = []
    chosen = next((o for o in options if o["id"] == rec), None)
    for s in ini["journey"]:
        steps.append({
            "id": s["id"], "name": s["name"],
            "threats": [{"id": t, "name": THREATS[t][0], "plain": THREATS[t][1]} for t in s["threats"]],
            "controls": [c["name"] for c in (chosen["controls"] if chosen else []) if c["step"] == s["id"]],
        })
    return {
        "initiative": {k: ini[k] for k in ("name", "pitch", "owner", "revenue_model", "regulatory_intent",
                                           "questions", "appetite_usd")},
        "inputs": {"volume_x": volume_x, "fraud_x": fraud_x,
                   "deadline_weeks": ini["deadline_weeks"] if deadline is None else deadline},
        "threats": {t: {"name": THREATS[t][0], "plain": THREATS[t][1], "reg": THREATS[t][2]} for t in ini["exposure_bps"]},
        "journey": steps,
        "options": options,
        "recommended": rec,
        "sensitivity": sensitivity,
        "decision_record": decision_record(ini, options, rec, sensitivity, volume_x, fraud_x, deadline),
    }


def usd(n):
    return f"${n:,.0f}"


def decision_record(ini, options, rec, sensitivity, volume_x, fraud_x, deadline):
    deadline = ini["deadline_weeks"] if deadline is None else deadline
    lines = [f"# Decision record: {ini['name']}", "",
             f"Business owner: {ini['owner']}", f"Launch window: {deadline} weeks",
             f"Revenue model: {ini['revenue_model']}",
             f"Assumptions: volume x{volume_x:g}, fraud x{fraud_x:g}; acceptable yearly loss {usd(ini['appetite_usd'])}.", ""]
    if rec is None:
        lines += ["## Decision", "", f"No option fits the {deadline}-week window. Ask for a later date or a smaller scope; "
                  "the fastest option is listed below for a phased launch.", ""]
    chosen = next((o for o in options if o["id"] == rec), None)
    if chosen:
        lines += ["## Decision", "", f"Build **{chosen['name']}**: {usd(chosen['total_cost'])} a year all-in "
                  f"({usd(chosen['residual_loss'])} expected loss, {usd(chosen['friction_cost'])} customers lost to friction, "
                  f"{usd(chosen['run_cost'])} to run), ready in {chosen['build_weeks']} weeks.", "",
                  "## Requirements for the delivery team", ""]
        lines += [f"- {c['name']} (at: {c['step']}; {c['weeks']} wk). Why: {c['reg']}" for c in chosen["controls"]]
        left = sorted(chosen["residual_by_threat"].items(), key=lambda kv: -kv[1])
        lines += ["", "## Risk the business accepts", ""]
        lines += [f"- {THREATS[t][0]}: about {usd(v)} a year remains." for t, v in left if v]
        lines += ["", f"Within the stated appetite: {'yes' if chosen['within_appetite'] else 'NO, the owner must sign a higher number'}.", ""]
    lines += ["## Options considered", ""]
    for o in options:
        state = "chosen" if o["id"] == rec else ("too slow for the window" if not o["feasible"] else "costs more")
        lines.append(f"- {o['name']}: {usd(o['total_cost'])} a year, {o['build_weeks']} weeks, {state}.")
    flips = [s for s in sensitivity if s["recommended"] != rec]
    lines += ["", "## When to revisit", ""]
    if flips:
        f = flips[0]
        lines.append(f"The recommendation changes if fraud runs at x{f['fraud_x']:g} of plan: "
                     f"{next((o['name'] for o in options if o['id'] == f['recommended']), 'no option fits')}. "
                     "Review at that loss rate.")
    else:
        lines.append("The recommendation holds from x0.5 to x4 of planned fraud. Review at the first quarterly loss report.")
    return "\n".join(lines)
