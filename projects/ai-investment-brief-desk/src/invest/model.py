"""Scoring, business case, sensitivity and board brief for a list of AI ideas."""

HORIZON = 36
RAMP = 6
MIN_DATA = 3
SWING = 0.3
DRIVERS = [
    ("volume", "Volume (hours or new revenue)"),
    ("unit", "Unit value (rate or margin)"),
    ("adoption", "Adoption"),
    ("build", "Build cost"),
    ("run", "Run cost"),
    ("months", "Months to build"),
]
DEFAULTS = {"adoption": 70, "discount": 12, "w_value": 40, "w_feasibility": 25, "w_risk": 15, "w_data": 20}


def benefit_per_year(idea: dict) -> float:
    """Yearly benefit at full adoption: hours saved (efficiency) or new margin (growth)."""
    if idea["track"] == "efficiency":
        return idea["volume"] * 12 * idea["unit"] * idea["share"] / 100
    return idea["volume"] * idea["unit"] / 100


def cash_flow(idea: dict, adoption: float, scale: dict | None = None) -> list[tuple[float, float]]:
    """(benefit, cost) for each of the 36 months."""
    s = scale or {}
    months = min(HORIZON, max(1, round(idea["months"] * s.get("months", 1))))
    build = idea["build"] * s.get("build", 1)
    run = idea["run"] * s.get("run", 1)
    used = min(1.0, adoption / 100 * s.get("adoption", 1))
    full = benefit_per_year(idea) * s.get("volume", 1) * s.get("unit", 1) / 12
    flow = []
    for m in range(1, HORIZON + 1):
        if m <= months:
            flow.append((0.0, build / months))
        else:
            flow.append((full * used * min(1.0, (m - months) / RAMP), run / 12))
    return flow


def npv(flow: list[tuple[float, float]], discount: float) -> float:
    rate = (1 + discount / 100) ** (1 / 12) - 1
    return sum((b - c) / (1 + rate) ** m for m, (b, c) in enumerate(flow, 1))


def payback_month(flow: list[tuple[float, float]]) -> int | None:
    total = 0.0
    for m, (b, c) in enumerate(flow, 1):
        total += b - c
        if total >= 0 and b > 0:
            return m
    return None


def case(idea: dict, a: dict) -> dict:
    flow = cash_flow(idea, a["adoption"])
    benefit = sum(b for b, _ in flow)
    tco = sum(c for _, c in flow)
    years = [
        {"year": y + 1, "benefit": round(sum(b for b, _ in flow[y * 12 : y * 12 + 12])), "cost": round(sum(c for _, c in flow[y * 12 : y * 12 + 12]))}
        for y in range(3)
    ]
    return {
        "benefit": round(benefit),
        "tco": round(tco),
        "npv": round(npv(flow, a["discount"])),
        "roi": round((benefit - tco) / tco * 100) if tco else None,
        "payback": payback_month(flow),
        "years": years,
    }


def sensitivity(idea: dict, a: dict) -> list[dict]:
    """NPV with each driver moved 30% down and up, largest swing first."""
    rows = []
    for key, label in DRIVERS:
        low, high = (round(npv(cash_flow(idea, a["adoption"], {key: 1 + d}), a["discount"])) for d in (-SWING, SWING))
        rows.append({"driver": key, "label": label, "down": low, "up": high, "swing": abs(high - low)})
    return sorted(rows, key=lambda r: -r["swing"])


def break_even_adoption(idea: dict, a: dict) -> int | None:
    """Lowest whole adoption percent with NPV of zero or more; None when even 100% loses money."""
    for pct in range(0, 101):
        if npv(cash_flow(idea, pct), a["discount"]) >= 0:
            return pct
    return None


def rank(ideas: list[dict], a: dict) -> list[dict]:
    cases = [case(i, a) for i in ideas]
    top = max([c["npv"] for c in cases] + [1])
    weights = [a["w_value"], a["w_feasibility"], a["w_risk"], a["w_data"]]
    total = sum(weights) or 1
    rows = []
    for idea, c in zip(ideas, cases, strict=True):
        value = max(0.0, c["npv"] / top) * 5
        parts = [value, idea["feasibility"], 6 - idea["risk"], idea["data"]]
        score = sum(w * p for w, p in zip(weights, parts, strict=True)) / total * 20
        if idea["data"] < MIN_DATA:
            verdict, why = "fix data first", f"data readiness {idea['data']} of 5; it needs {MIN_DATA}"
        elif c["npv"] <= 0:
            verdict, why = "does not pay", "costs more than it returns over 36 months"
        else:
            verdict, why = "eligible", ""
        rows.append({**idea, "case": c, "score": round(score), "value": round(value, 1), "verdict": verdict, "why": why})
    rows.sort(key=lambda r: (r["verdict"] != "eligible", -r["score"], -r["case"]["npv"]))
    for n, r in enumerate([r for r in rows if r["verdict"] == "eligible"][:2]):
        r["verdict"], r["why"] = "invest", f"rank {n + 1} by weighted score"
    return rows


def money(v: float) -> str:
    sign = "-" if v < 0 else ""
    v = abs(v)
    return f"{sign}${v / 1e6:.2f}M" if v >= 1e6 else f"{sign}${v / 1000:.0f}k"


def plan(idea: dict, a: dict, even: int | None) -> list[dict]:
    build = idea["months"]
    gate = "no adoption level pays back" if even is None else f"stop if adoption is under {even}% at month {build + RAMP}"
    return [
        {"when": "Weeks 1-3", "what": "Discovery and proof of value: interviews, workflow walk-through, data check, baseline measured"},
        {"when": f"Months 1-{build}", "what": f"Build the first release with {idea['users']}; agree the human review step"},
        {"when": f"Months {build + 1}-{build + RAMP}", "what": f"Roll out in groups, train, track weekly use against the {a['adoption']}% target"},
        {"when": f"Month {build + RAMP} decision", "what": f"Scale or stop: {gate}"},
    ]


def brief(rows: list[dict], picks: list[dict], a: dict, asked: int) -> str:
    if not picks:
        return "INVESTMENT BRIEF\nRecommendation: fund no build yet. No idea has both ready data and a positive 36-month return.\nNext step: data readiness work."
    lines = ["INVESTMENT BRIEF (made-up client, made-up figures)", f"Recommendation: fund {len(picks)} of {asked} ideas."]
    for r in picks:
        c, top = r["case"], r["sensitivity"][0]
        lines += [
            "",
            f"{r['name']} ({r['track']})",
            f"  36 months: benefit {money(c['benefit'])}, total cost {money(c['tco'])}, NPV {money(c['npv'])} at {a['discount']}%, ROI {c['roi']}%",
            f"  Payback: {'month ' + str(c['payback']) if c['payback'] else 'not within 36 months'}; adoption assumed {a['adoption']}%, "
            f"break-even {str(r['break_even']) + '%' if r['break_even'] is not None else 'none'}",
            f"  Biggest uncertainty: {top['label'].lower()} (NPV {money(top['down'])} to {money(top['up'])} at -30% / +30%)",
        ]
    held = [r for r in rows if r["verdict"] == "fix data first"]
    if held:
        lines += ["", "Held until the data is ready: " + ", ".join(r["name"] for r in held) + "."]
    lines += ["", "Asked of the board: approve discovery for the funded ideas and review at the scale-or-stop month."]
    return "\n".join(lines)


def assess(ideas: list[dict], a: dict) -> dict:
    a = {**DEFAULTS, **a}
    rows = rank(ideas, a)
    picks = [r for r in rows if r["verdict"] == "invest"]
    for r in picks:
        r["sensitivity"] = sensitivity(r, a)
        r["break_even"] = break_even_adoption(r, a)
        r["plan"] = plan(r, a, r["break_even"])
    return {"rows": rows, "brief": brief(rows, picks, a, len(ideas)), "assumptions": a}
