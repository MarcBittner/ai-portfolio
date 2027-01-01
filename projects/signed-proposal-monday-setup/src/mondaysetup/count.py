"""The 40 made-up proposals run through the same code, against an answer key written before it."""

import json

from mondaysetup.facts import DATA
from mondaysetup.setup import PARTS, set_up

KEY = DATA / "answer_key.json"
# Assumed minutes, not measured. The page lets the visitor open them.
HAND = {"contract": 20, "invoices": 45, "mailbox": 15, "folder": 30}
NOW = {"contract": 5, "invoices": 8, "mailbox": 4, "folder": 5}  # check the part and run what was prepared
ANSWER = 15  # a person answers the question of a stopped part


def _matches(result: dict, want: dict) -> bool:
    parts = result["parts"]
    for status, names in (("waits", want["waits"]), ("refused", want["refused"])):
        if sorted(n for n in PARTS if parts[n]["status"] == status) != sorted(names):
            return False
    rows = parts["invoices"]["rows"]
    got = {
        "end": parts["contract"]["end"],
        "last_notice_day": parts["contract"]["last_notice_day"],
        "total": parts["invoices"]["total"],
        "first_invoice": rows[0]["amount"] if rows else None,
        "twelfth_invoice": rows[11]["amount"] if len(rows) > 11 else None,
    }
    if "invoices" in want["waits"] and (rows or parts["invoices"]["commands"]):
        return False
    return all(want[k] is None or want[k] == got[k] for k in got)


def run_count(key: dict | None = None) -> dict:
    key = key or json.loads(KEY.read_text())
    untouched, stopped, wrong, now = 0, 0, [], 0
    for proposal_id, want in key.items():
        result = set_up(proposal_id)
        halted = [n for n in PARTS if result["parts"][n]["status"] != "ready"]
        now += sum(NOW.values()) + ANSWER * len(halted)
        if not _matches(result, want):
            wrong.append(proposal_id)
        elif halted:
            stopped += 1
        else:
            untouched += 1
    hand_minutes = sum(HAND.values())
    now_minutes = round(now / len(key))
    return {
        "proposals": len(key),
        "traps": sum(k["trap"] for k in key.values()),
        "untouched": untouched,
        "stopped": stopped,
        "wrong": len(wrong),
        "wrong_ids": wrong,
        "hand_minutes": hand_minutes,
        "now_minutes": now_minutes,
        "saved_percent": round(100 * (1 - now / len(key) / hand_minutes)),
        "goal_percent": 30,
        "assumed": {"hand": HAND, "now": NOW, "answer": ANSWER},
    }
