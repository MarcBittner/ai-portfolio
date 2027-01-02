"""The plan in plain words, shared by the page and the download."""

from buyercash import engine

CASE_COUNT = len(engine.CASES)
MONTHS = (
    "January February March April May June July August September October November December"
).split()


def money(amount: int) -> str:
    return f"-${-amount:,}" if amount < 0 else f"${amount:,}"


def month_name(data: engine.Data, month: int | None, never: str = "none in 36 months") -> str:
    if month is None:
        return never
    year, number = engine.calendar(data, month)
    return f"{MONTHS[number - 1]} {year}"


def kind_name(data: engine.Data, kind: str) -> str:
    return data.assumptions["kinds"][kind]["name"]


def row_of(plan: engine.Plan, kind: str) -> engine.Row:
    return next(r for r in plan.rows if r.kind == kind)


def lead_kind(plan: engine.Plan) -> str:
    """The kind whose month table goes with the sentence: the choice, else the closest."""
    if plan.choice:
        return plan.choice
    if plan.rivals:
        return plan.rivals[0]
    return plan.gap.kind if plan.gap else plan.rows[0].kind


def headline(data: engine.Data, plan: engine.Plan) -> str:
    a = data.assumptions
    if plan.verdict == "sell":
        row = row_of(plan, plan.choice)
        others = max(r.lasts for r in plan.rows if r.kind != plan.choice)
        why = (
            f"against {others} at most for any other kind"
            if others < a["min_cases"]
            else "and they bring the most over three years of the kinds that keep it lasting"
        )
        return (
            f"Sell to {a['kinds'][plan.choice]['long']} first: with them the money lasts in {row.lasts} of "
            f"{CASE_COUNT} timing cases, {why}."
        )
    if plan.verdict == "close":
        first, second = (a["kinds"][k]["long"] for k in plan.rivals)
        return f"Too close to call between {first} and {second}. {plan.question}"
    if plan.gap is None:
        return f"None yet: no kind has {a['min_buyers']} buyers who can really buy at this price."
    return (
        f"None yet: no kind of buyer keeps the money lasting in {a['min_cases']} of {CASE_COUNT} timing cases. "
        f"{kind_name(data, plan.gap.kind)} come closest ({row_of(plan, plan.gap.kind).lasts} of {CASE_COUNT}). "
        f"To reach {a['min_cases']} they need {money(plan.gap.dollars)} more cash by "
        f"{month_name(data, plan.gap.month)}."
    )


def tempting_kind(data: engine.Data, plan: engine.Plan) -> str:
    """The largest yearly license among the kinds not put first."""
    kinds = data.assumptions["kinds"]
    taken = {lead_kind(plan), *plan.rivals}
    return max((k for k in kinds if k not in taken), key=lambda k: kinds[k]["license_year"])


def tempting(data: engine.Data, plan: engine.Plan) -> str:
    a = data.assumptions
    kind = tempting_kind(data, plan)
    row = row_of(plan, kind)
    usual = row.usual
    lead = f"{kind_name(data, kind)} have a large yearly license ({money(a['kinds'][kind]['license_year'])}), but "
    if row.real < a["min_buyers"]:
        return lead + f"only {row.real} of them can really buy at this price."
    if usual.runs_out and (usual.first_payment is None or usual.first_payment > usual.runs_out):
        if usual.first_payment is None:
            return lead + "in the usual case they never pay within 36 months."
        late = usual.first_payment - usual.runs_out
        return lead + (
            f"their first payment comes in {month_name(data, usual.first_payment)}, "
            f"{late} months after ours is gone."
        )
    if row.lasts < a["min_cases"]:
        return lead + f"money lasts in only {row.lasts} of {CASE_COUNT} timing cases."
    best = row_of(plan, lead_kind(plan)).usual.sales
    return lead + f"they bring less over three years: {money(usual.sales)} against {money(best)}."


def compare(data: engine.Data, before: engine.Plan, now: engine.Plan) -> str:
    a = data.assumptions
    limit = a["quick_purchase_limit"]
    ratio = now.price / before.price
    times = "twice as much" if ratio == 2 else "half as much" if ratio == 0.5 else None
    step = now.price - before.price
    more = f"{money(abs(step))} {'more' if step > 0 else 'less'}"
    parts = [f"each trial brings {times or more}"]
    if before.price <= limit < now.price:
        parts.append(f"it passes the {money(limit)} line for quick government purchases")
    elif now.price <= limit < before.price:
        parts.append(f"it is back under the {money(limit)} line for quick government purchases")
    had, has = (sum(r.real for r in p.rows) for p in (before, now))
    if has < had:
        parts.append(f"it is over what {had - has} of {had} buyers can sign or have budgeted")
    elif has > had:
        parts.append(f"{has - had} more buyers can sign it")
    kind = lead_kind(before)
    text = f"At {money(now.price)}: {', '.join(parts)}. "
    text += (
        f"Money lasts for {a['kinds'][kind]['long']} in {row_of(now, kind).lasts} of {CASE_COUNT} cases, "
        f"before {row_of(before, kind).lasts}. "
    )
    return text + _choice_change(data, before, now)


def _choice_change(data: engine.Data, before: engine.Plan, now: engine.Plan) -> str:
    def said(plan: engine.Plan) -> str:
        if plan.verdict == "sell":
            return kind_name(data, plan.choice).lower()
        return "too close to call" if plan.verdict == "close" else "none yet"

    if said(before) == said(now):
        return f"Same choice: {said(now)}."
    return f"The choice moves from {said(before)} to {said(now)}."
