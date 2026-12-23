"""Program rules as pure functions. Money is integer cents."""

TAX_AND_FEES_PCT = 8


def monthly_payment(amount_cents: int, apr: float, term: int) -> int:
    rate = apr / 1200
    if rate == 0:
        return round(amount_cents / term)
    return round(amount_cents * rate / (1 - (1 + rate) ** -term))


def amount_financed(price_cents: int, down_cents: int) -> int:
    return price_cents + price_cents * TAX_AND_FEES_PCT // 100 - down_cents


def evaluate(program, deal: dict) -> dict:
    """One program's answer for one deal: approved, or declined with every reason and, if a larger
    down payment alone would fix it, the down payment that does."""
    price, down = deal["price_cents"], deal["down_cents"]
    term = min(deal["term"], program.max_term)
    apr = float(program.apr)
    amount = amount_financed(price, down)
    payment = monthly_payment(amount, apr, term)
    max_amount = price * program.max_advance_pct // 100
    room = deal["income_cents"] * program.max_payment_pct // 100 - deal["debt_cents"]

    reasons = []
    if deal["score"] < program.min_score:
        reasons.append(f"Credit score {deal['score']} is under the minimum of {program.min_score}.")
    score_ok = not reasons
    if amount > max_amount:
        reasons.append(f"Amount financed is over {program.max_advance_pct}% of the unit price.")
    if payment > room:
        reasons.append(
            f"Payment plus current debt is over {program.max_payment_pct}% of monthly income."
        )

    counter_down = None
    if reasons and score_ok and room > 0:
        lo, hi = down, amount_financed(price, 0)
        while lo < hi:
            mid = (lo + hi) // 2
            left = amount_financed(price, mid)
            if left <= max_amount and monthly_payment(left, apr, term) <= room:
                hi = mid
            else:
                lo = mid + 1
        counter_down = -(-lo // 10_000) * 10_000  # round up to $100
        if counter_down >= price:
            counter_down = None

    return {
        "program_id": program.id,
        "program": program.name,
        "captive": bool(program.brand),
        "approved": not reasons,
        "apr": apr,
        "term": term,
        "amount_cents": amount,
        "payment_cents": payment,
        "reasons": reasons,
        "counter_down_cents": counter_down,
    }


def decide(programs, deal: dict) -> list[dict]:
    matching = [
        p for p in programs
        if deal["unit_type"] in p.unit_types and p.brand in ("", deal["brand"])
    ]
    offers = [evaluate(p, deal) for p in matching]
    return sorted(offers, key=lambda o: (not o["approved"], o["payment_cents"]))


def stipulations_for(unit_type: str) -> list[str]:
    base = ["Signed contract", "Proof of income", "Photo ID", "Proof of insurance"]
    extra = {"Boat": "Hull and motor serial numbers", "RV": "Title application"}
    return base + ([extra[unit_type]] if unit_type in extra else ["Unit VIN"])
