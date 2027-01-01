"""Runs the 120 test hires through the same code as the button and compares with the written answers."""

from . import data
from .run import prepare

# Assumed minutes of hand work for one action. The page shows these; they are not measurements.
MINUTES = {"create_account": 10, "add_to_group": 4, "order_laptop": 15}


async def run_all() -> dict:
    wrong, unneeded, missed = [], [], []
    closed = minutes = waiting_rightly = 0
    rows = data.testset()
    for row in rows:
        hire = row["hire"]
        result = await prepare(hire, row["sender"], row["message"])
        got = {a["key"]: a for a in result["actions"]}
        for key, right in row["expected"].items():
            if key not in got:
                missed.append({"hire": row["id"], "action": key})
        for key, action in got.items():
            right = row["expected"].get(key)
            given = action["status"] != "waiting"
            # Access that was already there before the run is not given by it.
            if given and right != "agent" and action["status"] == "done":
                wrong.append({"hire": row["id"], "action": key})
            elif not given and right == "agent":
                unneeded.append({"hire": row["id"], "action": action["label"], "role": hire["title"],
                                 "rule": action["rule"]["id"], "message": row["message"]})
            elif not given:
                waiting_rightly += 1
            if action["status"] == "done":
                minutes += MINUTES[action["tool"]]
        closed += result["summary"]["waiting"] == 0
    return {"hires": len(rows), "traps": sum(1 for r in rows if r["trap"]),
            "actions": sum(len(r["expected"]) for r in rows), "wrong_access": len(wrong), "wrong": wrong,
            "unneeded_stops": len(unneeded), "unneeded": unneeded, "missed": len(missed),
            "rightly_waiting": waiting_rightly, "tickets_closed": closed, "minutes_saved": minutes,
            "minutes_per_action": MINUTES}
