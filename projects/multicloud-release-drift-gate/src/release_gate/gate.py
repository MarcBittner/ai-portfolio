"""The release decision. Only this module decides; the model never changes it."""

from .slo import RESTORE_MAX_AGE_DAYS


def decide(found, slo, restore_age_days):
    reasons = []
    blocking = [f for f in found if f["severity"] == "block"]
    if blocking:
        ids = ", ".join(f["id"] for f in blocking)
        reasons.append(f"{len(blocking)} blocking drift item(s): {ids}")
    if slo["alert"] != "ok":
        reasons.append(f"error budget is burning ({slo['alert']}, {slo['burn']['1h']}x over 1h)")
    if restore_age_days > RESTORE_MAX_AGE_DAYS:
        reasons.append(f"last tested restore was {restore_age_days} days ago "
                       f"(limit {RESTORE_MAX_AGE_DAYS})")
    if not reasons:
        action = "promote"
    elif blocking:
        action = "reapply"
    elif slo["alert"] != "ok":
        action = "rollback"
    else:
        action = "hold"
    return {"verdict": "HOLD" if reasons else "PROMOTE", "action": action, "reasons": reasons}


ACTIONS = {
    "promote": "Promote this release to the next environment.",
    "reapply": "Re-apply the Terraform plan to return the environment to what is in git.",
    "rollback": "Roll the release back to the previous image.",
    "hold": "Hold the release and run the restore drill first.",
}
