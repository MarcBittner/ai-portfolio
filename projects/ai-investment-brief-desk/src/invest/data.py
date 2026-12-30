"""Made-up ideas for a made-up home-services company."""


def _idea(name, track, volume, unit, share, build, run, months, feasibility, risk, data, users):
    return {
        "name": name, "track": track, "volume": volume, "unit": unit, "share": share, "build": build, "run": run,
        "months": months, "feasibility": feasibility, "risk": risk, "data": data, "users": users,
    }


IDEAS = [
    _idea("Claims intake triage agent", "efficiency", 2400, 38, 45, 220_000, 60_000, 4, 4, 2, 4, "two claims teams"),
    _idea("Technician visit summaries", "efficiency", 900, 42, 60, 90_000, 24_000, 3, 5, 1, 4, "one field region"),
    _idea("Renewal offer assistant", "growth", 1_800_000, 35, 0, 180_000, 45_000, 5, 3, 3, 3, "the renewals desk"),
    _idea("Parts demand forecast", "efficiency", 600, 55, 50, 260_000, 50_000, 6, 3, 2, 2, "the supply planners"),
    _idea("Customer self-service chat", "efficiency", 1500, 30, 35, 310_000, 90_000, 6, 3, 4, 3, "web customers"),
    _idea("Invoice exception matching", "efficiency", 350, 45, 55, 120_000, 30_000, 3, 4, 2, 5, "the finance team"),
    _idea("Predictive maintenance plan product", "growth", 2_600_000, 40, 0, 450_000, 120_000, 9, 2, 4, 1, "a pilot customer group"),
]
