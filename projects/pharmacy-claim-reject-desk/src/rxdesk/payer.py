"""A simulated insurer: re-adjudicates a claim after a fix is applied."""
from __future__ import annotations

from rxdesk.resolver import TODAY, earliest_refill


def adjudicate(reject_code: str, facts: dict) -> str | None:
    """Returns None when the claim pays, otherwise the reject code it still fails with."""
    override = facts.get("override")
    if reject_code == "07":
        return None if facts.get("submitted_member_id") == facts.get("card_member_id") else "07"
    if reject_code == "79":
        due = earliest_refill(facts["last_fill"], facts["last_days_supply"])
        return None if override == "vacation" or due <= TODAY else "79"
    if reject_code == "76":
        return None if facts["qty"] <= facts["plan_max_qty"] else "76"
    if reject_code == "75":
        return None if facts.get("pa_on_claim") else "75"
    if reject_code == "88":
        return None if override == "dur" else "88"
    return reject_code
