"""Funnel maths, channel verdicts, the 30-day plan and the budget scenario. All deterministic."""

from growth_plan.data import ACV, STAGES

HOURLY = 60
MIN_WON_FOR_VERDICT = 3
DIMINISHING = 0.25


def totals(rows: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for r in rows:
        t = out.setdefault(r["channel"], {"spend": 0, "hours": 0, **dict.fromkeys(STAGES, 0)})
        for k in ("spend", "hours", *STAGES):
            t[k] += r[k]
    return out


def rates(t: dict) -> list[float]:
    return [t[b] / t[a] if t[a] else 0.0 for a, b in zip(STAGES, STAGES[1:], strict=False)]


def cost(t: dict) -> float:
    return t["spend"] + t["hours"] * HOURLY


def channel_table(rows: list[dict]) -> list[dict]:
    tot = totals(rows)
    out = []
    for name, t in tot.items():
        r = rates(t)
        cac = cost(t) / t["won"] if t["won"] else None
        out.append({
            "channel": name, "visits": t["visits"], "won": t["won"], "spend": t["spend"], "hours": t["hours"],
            "rates": [round(x, 4) for x in r], "cac": round(cac) if cac else None,
            "payback_months": round(cac / (ACV / 12), 1) if cac else None,
            "weakest_stage": weakest_stage(name, r, tot),
        })
    return sorted(out, key=lambda c: (c["cac"] is None, c["cac"] or 0))


def weakest_stage(name: str, r: list[float], tot: dict[str, dict]) -> str:
    others = [rates(t) for n, t in tot.items() if n != name]
    best = [max(o[i] for o in others) for i in range(len(r))]
    gaps = [r[i] / best[i] if best[i] else 1 for i in range(len(r))]
    i = min(range(len(gaps)), key=gaps.__getitem__)
    return f"{STAGES[i]} -> {STAGES[i + 1]}"


def verdicts(table: list[dict]) -> list[dict]:
    paid = [c["cac"] for c in table if c["cac"]]
    median = sorted(paid)[len(paid) // 2]
    out = []
    for c in table:
        if c["cac"] is None:
            v = "cut" if c["spend"] else "fix"
        elif c["won"] < MIN_WON_FOR_VERDICT:
            v = "fix"
        elif c["cac"] <= median * 0.8:
            v = "scale"
        elif c["cac"] >= median * 1.6:
            v = "cut"
        else:
            v = "fix"
        out.append({**c, "verdict": v})
    return out


def _cost_text(c: dict) -> str:
    return f"cost per account ${c['cac']:,}" if c["cac"] else "no accounts won"


def plan(table: list[dict]) -> list[dict]:
    scale = [c for c in table if c["verdict"] == "scale"]
    cut = [c for c in table if c["verdict"] == "cut"]
    fix = [c for c in table if c["verdict"] == "fix"]
    total_won = sum(c["won"] for c in table)
    weeks = [
        {"week": 1, "theme": "Read the data and fix tracking", "actions": [
            f"Rebuild the funnel for all {len(table)} channels from visit to won account, "
            "with one definition of 'connected a repo' and 'qualified'.",
            f"Baseline: {total_won} won accounts in six months; record cost per account by channel.",
            "Interview the five most recent customers on how they found the product and what made them connect a repository.",
        ]},
        {"week": 2, "theme": "Stop the waste", "actions": [
            *[f"Pause {c['channel']} ({_cost_text(c)}); keep only the audience that connected a repo." for c in cut],
            *[f"Fix {c['channel']}: worst step is {c['weakest_stage']}." for c in fix[:2]],
        ]},
        {"week": 3, "theme": "Back what works", "actions": [
            *[f"Double the cadence on {c['channel']} (cost per account ${c['cac']:,}, "
              f"payback {c['payback_months']} months)." for c in scale],
            "Publish one technical write-up that shows a finding, the exploit chain and the fix pull request.",
        ]},
        {"week": 4, "theme": "Set the rhythm", "actions": [
            "Start a monthly pipeline review: new accounts, cost per account, trial-to-connected rate.",
            "Agree the new-accounts goal and the bonus metric with the founders.",
            "Brief the advisor on the first month's numbers and the next month's tests.",
        ]},
    ]
    return weeks


def scenario(table: list[dict], shift_pct: int) -> dict:
    shift_pct = max(0, min(100, shift_pct))
    cut = [c for c in table if c["verdict"] == "cut"]
    scale = [c for c in table if c["verdict"] == "scale"]
    freed = sum(c["spend"] for c in cut) * shift_pct / 100
    lost = sum(c["won"] for c in cut) * shift_pct / 100
    base = sum(c["won"] for c in table)
    hours = sum(c["hours"] for c in cut) * shift_pct / 100
    extra_hours = hours
    gain = 0.0
    if scale:
        per_hour = sum(c["won"] / c["hours"] for c in scale) / len(scale)
        gain = extra_hours * per_hour * DIMINISHING
    return {"shift_pct": shift_pct, "freed_spend": round(freed), "freed_hours": round(hours),
            "accounts_lost": round(lost, 1), "accounts_gained": round(gain, 1),
            "net": round(gain - lost, 1), "base_accounts": base}


def describe(table: list[dict]) -> str:
    lines = []
    for c in table:
        cac = f"${c['cac']:,}" if c["cac"] else "n/a"
        lines.append(f"{c['channel']}: {c['won']} accounts, cost per account {cac}, "
                     f"weakest step {c['weakest_stage']}, verdict {c['verdict']}")
    return "; ".join(lines)
