from datetime import datetime, timedelta

from releasegate.dataset import Row, build
from releasegate.rules import Rule

START = datetime(2026, 1, 1)


def row(n, day, account, device=None, *, amount=10.0, outcome="real", stopped_by="", **extra):
    base = {
        "cashout_id": f"C{n}", "requested_at": START + timedelta(days=day), "account_id": account,
        "device_id": device or f"D-{account}", "network_id": f"N-{account}", "payout_id": f"P-{account}",
        "partner": "Alpha", "amount": amount, "account_age_days": 50, "minutes_to_complete": 40, "offer_share": 30,
        "emulator": False, "vpn": False, "stopped_by": stopped_by, "outcome": outcome}
    return Row(**{**base, **extra})


def frame(rows, window=30):
    """The last request is always on day 60, so with a 30 day window days 0 to 30 are judged."""
    return build([*rows, row(999, 60, "clock")], window)


def rule(id="R9", action="block", **conditions):
    ops = {"ge": ">=", "le": "<=", "is": "is"}
    return Rule(id=id, name=id, action=action, conditions=[
        {"signal": k.rsplit("_", 1)[0], "op": ops[k.rsplit("_", 1)[1]], "value": v} for k, v in conditions.items()])
