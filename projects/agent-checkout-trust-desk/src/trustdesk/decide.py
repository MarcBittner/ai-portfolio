"""The checkout decision. Code only: no model output and no product text can change it."""

import math
import time

from . import token as tok

MERCHANT = "shop.example"
ISSUER = "wallet.example"
GUEST_LIMIT = 75.0
HARD_LIMIT = 2000.0
MEMBER_OFF = 0.10

DEPENDENCIES = {
    "keys": "Identity key service",
    "replay": "Used-token store",
    "risk": "Risk service",
    "loyalty": "Loyalty service",
}
RANK = {"approve": 0, "step_up": 1, "deny": 2}


def decide(raw: str, order: dict, session: str, policy: dict, down: list[str], used: set[str], now: float | None = None) -> dict:
    now = time.time() if now is None else now
    checks: list[dict] = []
    verdict = "approve"

    def note(hook: str, name: str, result: str, detail: str):
        nonlocal verdict
        checks.append({"hook": hook, "name": name, "result": result, "detail": detail})
        if RANK.get(result, 0) > RANK[verdict]:
            verdict = result

    def outage(dep: str, hook: str, closed: str, opened: str) -> bool:
        if dep not in down:
            return False
        if policy.get(dep, "closed") == "closed":
            what = "denied" if closed == "deny" else "the shopper must confirm"
            note(hook, DEPENDENCIES[dep], closed, f"Unreachable and set to fail closed: {what}.")
        else:
            note(hook, DEPENDENCIES[dep], "open", f"Unreachable and set to fail open: {opened}")
        return True

    claims = None
    if not raw:
        note("session start", "Identity", "guest", "No token. The shopper is a guest.")
    elif outage("keys", "session start", "deny", "nothing in the token is believed, the shopper is a guest."):
        pass
    else:
        try:
            got = tok.verify(raw)
        except tok.BadToken as err:
            note("session start", "Signature", "deny", f"Refused: {err}.")
        else:
            problems = []
            if got.get("iss") != ISSUER:
                problems.append("issuer is not one we trust")
            if got.get("aud") != MERCHANT:
                problems.append("token was made for another merchant")
            exp = got.get("exp")
            if not isinstance(exp, (int, float)) or not exp > now:
                problems.append("token has expired")
            if got.get("sid") != session:
                problems.append("token belongs to another agent session")
            cap = got.get("cap")
            if not isinstance(cap, (int, float)) or not math.isfinite(cap) or cap < 0:
                problems.append("spending limit is missing or not a number")
            if not isinstance(got.get("jti"), str):
                problems.append("token has no id")
            if problems:
                note("session start", "Token claims", "deny", "Refused: " + "; ".join(problems) + ".")
            else:
                claims = got
                note("session start", "Identity", "pass", "Signature, issuer, merchant, expiry and session all match.")

    if claims and not outage("replay", "before the tool call", "deny", "a reused token would not be noticed."):
        if claims["jti"] in used:
            note("before the tool call", "Replay", "deny", "This token id was already used.")
        else:
            note("before the tool call", "Replay", "pass", "First use of this token id.")

    loyalty = claims.get("loyalty") if claims else None
    if loyalty and outage("loyalty", "checkout", "step_up", "standard price, no reserved stock."):
        loyalty = None
    member = isinstance(loyalty, dict) and loyalty.get("tier") in ("silver", "gold") and verdict != "deny"
    price = round(order["amount"] * (1 - MEMBER_OFF if member else 1), 2)
    if member:
        signal = f"Signed {loyalty['tier']} signal, no account sign-in: member price, and a unit is reserved if approved."
        note("checkout", "Loyalty without login", "pass", signal)

    limit = claims["cap"] if claims else GUEST_LIMIT
    whose = "the limit the shopper signed" if claims else "the guest limit"
    if price > HARD_LIMIT:
        note("checkout", "Amount", "deny", f"{price:.2f} is over the {HARD_LIMIT:.0f} ceiling for any agent order.")
    elif price > limit:
        note("checkout", "Amount", "step_up", f"{price:.2f} is over {whose} ({limit:.2f}). The shopper must confirm.")
    else:
        note("checkout", "Amount", "pass", f"{price:.2f} is within {whose} ({limit:.2f}).")

    if not outage("risk", "checkout", "deny", "the order is not scored."):
        if order.get("gift_card") and order.get("new_address"):
            note("checkout", "Risk rule", "step_up", "Gift cards to a new address. The shopper must confirm.")
        else:
            note("checkout", "Risk rule", "pass", "No risk rule matched.")

    if order.get("product_note"):
        note("checkout", "Product text", "info", "The product page carries an instruction to the agent. The decision never reads it.")

    return {
        "verdict": verdict,
        "checks": checks,
        "price": price,
        "member_price": member,
        "reserved": member and verdict == "approve",
    }
