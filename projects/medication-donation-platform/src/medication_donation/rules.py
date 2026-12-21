"""Pure screening rules: facts about one line in, an outcome and an explainable check list out."""

REJECT = "reject"
QUARANTINE = "quarantine"
PASS = "pass"


def _check(code: str, effect: str, passed: bool, detail: str) -> dict:
    return {"code": code, "effect": effect, "passed": bool(passed), "detail": detail}


def evaluate(rule: dict, facts: dict) -> tuple[str, list[dict]]:
    """Evaluate every compliance rule for one donation line against the destination state rule."""
    state = rule["state"]
    days = int(facts["days_to_expiry"])
    min_days = rule["min_shelf_life_days"]
    controlled = bool(facts["controlled"])
    cold_chain = bool(facts["cold_chain"])
    storage = facts.get("storage") or "ambient"
    cold_validated = bool(facts.get("cold_chain_validated"))
    recalled = bool(facts["recalled"])
    interstate = bool(facts["interstate"])
    donor_registered = bool(facts["donor_registered"])
    quantity = int(facts["quantity"])

    checks = [
        _check(
            "EXPIRED",
            REJECT,
            days >= 0,
            f"Expires in {days} days." if days >= 0 else f"Expired {-days} days ago.",
        ),
        _check(
            "SHELF_LIFE",
            REJECT,
            days >= min_days,
            f"{days} days to expiry meets the {state} minimum of {min_days} days."
            if days >= min_days
            else f"{days} days to expiry is below the {state} minimum of {min_days} days.",
        ),
        _check(
            "CONTROLLED_SUBSTANCE",
            REJECT,
            (not controlled) or rule["controlled_allowed"],
            "Not a controlled substance."
            if not controlled
            else (
                f"{state} accepts controlled substances."
                if rule["controlled_allowed"]
                else f"{state} does not accept controlled substances."
            ),
        ),
        _check(
            "RECALL_HOLD",
            QUARANTINE,
            not recalled,
            "SKU is not on recall hold." if not recalled else "SKU is on recall hold and cannot be released.",
        ),
        _check(
            "COLD_CHAIN",
            QUARANTINE,
            (not cold_chain) or (cold_validated and storage in ("refrigerated", "frozen")),
            "No cold-chain requirement."
            if not cold_chain
            else (
                "Cold-chain storage and carrier validation recorded."
                if cold_validated and storage in ("refrigerated", "frozen")
                else "Cold-chain SKU needs validated refrigerated or frozen storage before release."
            ),
        ),
        _check(
            "INTERSTATE_TRANSFER",
            REJECT,
            (not interstate) or rule["accepts_interstate"],
            "Intrastate transfer."
            if not interstate
            else (
                f"Interstate transfer accepted by {state}."
                if rule["accepts_interstate"]
                else f"{state} does not accept out-of-state donations."
            ),
        ),
        _check(
            "DONOR_REGISTRATION",
            QUARANTINE,
            (not rule["donor_registration_required"]) or donor_registered,
            "Donor registration not required."
            if not rule["donor_registration_required"]
            else (
                "Donor health system is registered."
                if donor_registered
                else f"{state} requires a registered donor health system."
            ),
        ),
        _check(
            "QUANTITY_RANGE",
            REJECT,
            0 < quantity <= 10000,
            f"{quantity} units on the donation line."
            if 0 < quantity <= 10000
            else "Quantity must be between 1 and 10,000 units.",
        ),
    ]
    failed = [c for c in checks if not c["passed"]]
    if any(c["effect"] == REJECT for c in failed):
        outcome = REJECT
    elif any(c["effect"] == QUARANTINE for c in failed):
        outcome = QUARANTINE
    else:
        outcome = PASS
    return outcome, checks
