"""The rules on the invented desk: three live, four waiting."""

from .records import SAMPLE, read_csv

SETTINGS = {"analysts": 4, "case_hours": 25, "open_wait_h": 24, "hold_bar": 90, "review_bar": 50}


def _rule(rule_id, name, threat, asked, hours, conditions, live=None):
    draft = [{"signal": s, "op": op, "value": v} for s, op, v in conditions]
    return {"id": rule_id, "name": name, "threat": threat, "asked": asked, "hours_per_case": hours, "draft": draft,
            "running": {"level": live, "conditions": draft} if live else None}


RULES = [
    _rule("solver", "Solver match", "RTA / solver use", "hold", 4.5,
          [("solver_rate", ">=", 86), ("decisions", ">=", 200)]),
    _rule("timing", "Even think time", "Bots", "hold", 3,
          [("think_spread_ms", "<=", 400), ("longest_session_h", ">=", 14)]),
    _rule("oneway", "One-way chips", "Chip dumping", "hold", 3,
          [("one_way_share", ">=", 70), ("strong_folds", ">=", 3)]),
    _rule("bonus", "Bonus ring", "Bonus abuse", "review", 1.5,
          [("wallet_accounts", ">=", 3), ("bonus_share", ">=", 60)]),
    _rule("device", "Same device, same table", "Collusion / multi-accounting", "hold", 2.5,
          [("device_tables", ">=", 5)], "hold"),
    _rule("takeover", "New device, then withdrawal", "Account takeover", "hold", 1.5,
          [("new_device_withdrawals", ">=", 1)], "hold"),
    _rule("vpn", "VPN login", "Account takeover", "review", 2, [("vpn_logins", ">=", 3)], "review"),
]


def sample_text():
    return SAMPLE.read_text(encoding="utf-8")


_ROWS = read_csv(sample_text())


def sample_rows():
    return _ROWS
