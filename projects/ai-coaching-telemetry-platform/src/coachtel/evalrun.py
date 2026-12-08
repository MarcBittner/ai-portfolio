"""The eval tab: extractor quality, measurement validity and privacy invariants."""

import json
from pathlib import Path

from coachtel import llm, seed
from coachtel.evalset import labelled
from coachtel.rollup import rollup
from coachtel.skills import SKILLS, rule_extract

BASELINE = json.loads((Path(__file__).parent / "eval_baseline.json").read_text())
TOLERANCE = 0.02


def _score(pred_by_case: dict, cases) -> dict:
    out = {}
    for skill in SKILLS:
        tp = fp = fn = exact = both = 0
        for cid, _, gold in cases:
            pred = pred_by_case.get(cid)
            if pred is None:
                continue
            g, p = gold.get(skill, 0), pred.get(skill, 0)
            tp += bool(g and p)
            fp += bool(p and not g)
            fn += bool(g and not p)
            if g and p:
                both += 1
                exact += g == p
        prec = tp / (tp + fp) if tp + fp else 1.0
        rec = tp / (tp + fn) if tp + fn else 1.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        out[skill] = {"precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3),
                      "level_exact": round(exact / both, 3) if both else None,
                      "support": tp + fn}
    return out


def extractor_eval() -> dict:
    """Gate on the hand-written set. The generated sessions share the extractor's cue
    vocabulary, so they only prove consistency and are reported separately."""
    cases = labelled()
    preds = {cid: {s.skill: s.level for s in rule_extract(turns)} for cid, turns, _ in cases}
    hand = [c for c in cases if not c[0].startswith("s-")]
    gen = [c for c in cases if c[0].startswith("s-")]
    per_skill = _score(preds, hand)
    macro = round(sum(v["f1"] for v in per_skill.values()) / len(per_skill), 3)
    gate = [
        {"skill": s, "f1": v["f1"], "baseline": BASELINE[s], "ok": v["f1"] >= BASELINE[s] - TOLERANCE}
        for s, v in per_skill.items()
    ]
    gen_macro = _score(preds, gen)
    return {"hand_cases": len(hand), "generated_cases": len(gen), "per_skill": per_skill,
            "macro_f1": macro, "gate": gate, "gate_ok": all(g["ok"] for g in gate),
            "generated_macro_f1": round(sum(v["f1"] for v in gen_macro.values()) / len(gen_macro), 3),
            "provider": "offline rules"}


def validity_eval(rl: dict) -> dict:
    """Does the telemetry recover the effect we seeded? True effect in skill-level points
    over the five-skill mean is approximated by slope * (recent mid - base mid) / span."""
    span = (seed.WEEKS - 1)
    rows = []
    for t in rl["teams"]:
        slope = seed.TEAM_SLOPE[t["team"]]
        true = round(slope * ((5.5 - 1.5) / span), 2)
        imp = t["improvement"]
        rows.append({"team": t["team"], "seeded_gain": true, "measured": imp.get("delta"),
                     "ci95": imp.get("ci95"), "verdict": imp.get("verdict")})
    flat_ok = all(r["verdict"] == "no clear change" for r in rows if seed.TEAM_SLOPE[r["team"]] == 0)
    up_ok = all(r["verdict"] == "sharper" for r in rows if seed.TEAM_SLOPE[r["team"]] >= 1.0)
    return {"teams": rows, "flat_control_not_flagged": flat_ok, "improving_teams_flagged": up_ok}


def privacy_invariants(plat) -> list[dict]:
    rl = rollup(plat.telemetry)
    blob = json.dumps(rl)
    users = plat.private.execute("SELECT uid, name, pid FROM users").fetchall()
    leaked = [u["uid"] for u in users if u["uid"] in blob or u["name"] in blob or u["pid"] in blob]
    quotes = [r["quote"] for r in plat.private.execute("SELECT quote FROM proposals")]
    quote_leak = [q for q in quotes if q in blob]
    tel_cols = {r["name"] for r in plat.telemetry.execute("PRAGMA table_info(events)")}
    small = [g for g in rl["suppressed_groups"]]
    in_cells = {c["team"] for c in rl["skill_grid"]} | {t["team"] for t in rl["teams"]}
    return [
        {"check": "roll-up payload contains no user id, name or pseudonym", "ok": not leaked},
        {"check": "roll-up payload contains no coaching quote", "ok": not quote_leak},
        {"check": "telemetry store has no text column", "ok": tel_cols == {"proposal_id", "pid", "team", "week", "skill", "level"}},
        {"check": f"groups under k={rl['k']} are absent from every cell and total",
         "ok": all(g["group"] not in in_cells for g in small)},
        {"check": "the connection leaders query can see only the events and consent tables",
         "ok": {r["name"] for r in plat.telemetry.execute(
             "SELECT name FROM sqlite_master WHERE type='table'")} == {"events", "consent"}},
    ]


def model_eval(plat, visitor: str, n: int = 4) -> dict:
    """Same labelled cases, model tier, validator in the loop. Small on purpose: CPU model."""
    cases = [c for c in labelled() if c[0].startswith("h")][:n]
    names = plat.names()
    preds, tiers, rejected, fallbacks = {}, set(), 0, 0
    for cid, turns, _ in cases:
        scrubbed = [llm.scrub(t, names) for t in turns]
        try:
            sigs, rej, tier, label = llm.model_extract(scrubbed, visitor)
        except llm.GatewayUnavailable:
            fallbacks += 1
            continue
        tiers.add(f"{tier}: {label}" if label else tier)
        rejected += len(rej)
        preds[cid] = {s.skill: s.level for s in sigs}
    out = {"cases_requested": len(cases), "answered_by_model": len(preds), "fell_back": fallbacks,
           "validator_rejections": rejected, "tiers": sorted(tiers)}
    if preds:
        scored = _score(preds, cases)
        out["per_skill"] = scored
        rules = _score({c: {s.skill: s.level for s in rule_extract(t)} for c, t, _ in cases
                        if c in preds}, [c for c in cases if c[0] in preds])
        out["rules_on_same_cases"] = {s: v["f1"] for s, v in rules.items()}
    return out


