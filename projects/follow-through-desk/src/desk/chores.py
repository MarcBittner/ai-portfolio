"""Which repeated chore to automate first: shortest payback of the build time."""

CHECK_SHARE = 0.2


def rank(chores: list[dict]) -> list[dict]:
    out = []
    for c in chores:
        spent = c["per_week"] * c["minutes"] / 60
        saved = spent * (1 - CHECK_SHARE if c["needs_check"] else 1)
        payback = c["build_hours"] / saved if saved > 0 else None
        out.append(
            {
                **c,
                "hours_now": round(spent, 1),
                "hours_saved": round(saved, 1),
                "payback_weeks": None if payback is None else round(payback, 1),
                "first_year_hours": round(saved * 48 - c["build_hours"]),
                "_order": float("inf") if payback is None else payback,
            }
        )
    out.sort(key=lambda c: (c.pop("_order"), c["name"]))
    return out
