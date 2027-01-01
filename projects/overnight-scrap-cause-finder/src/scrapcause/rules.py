"""The plain rule-based answer, used when a model gateway is set and fails, or nothing was recorded."""
from .checks import SPEED_CAUSES, proven, rules_out
from .gather import Gathered, plant_time

PLAIN = {"setting_left_over": "the puller kept the speed of the tube before",
         "wrong_revision": "a withdrawn procedure revision was loaded",
         "speed_changed_by_hand": "the puller speed was changed by hand",
         "bad_resin_lot": "the new resin lot is bad", "worn_cutter": "the cutter is worn",
         "gauge_drift": "the wall gauge reads wrong", "cooling_water": "the cooling water ran too warm"}


def write(g: Gathered) -> dict:
    f, found = g.facts, proven(g)
    cause = next(iter(found)) if len(found) == 1 else "not_settled"
    rows = [x for x in g.sent if x["record"] == "log" and x["row"].get("kind") == "row" and x["row"]["line"] == 4]
    change = [x["id"] for x in g.sent if x["record"] == "order" and x["row"]["kind"] == "changeover"]
    sentences = []
    if change:
        sentences.append((f"The tube on Line 4 changed at {plant_time(f['change_at'])}.", change))
    if rows:
        last = rows[-1]
        r = last["row"]
        sentences.append(((f"The last reading shows the puller at {r['puller']:.1f} m/min and the wall at "
                          f"{r['wall']:.3f} mm."), [last["id"]]))
    if cause != "not_settled":
        before = [x["id"] for x in g.sent if x["record"] in ("log", "order") and x["at"] < f["rise_at"]][-1:]
        against = [x["id"] for x in g.sent if rules_out(x, g)][:1]
        calc = [x["id"] for x in g.sent if x["record"] == "calc" and cause in SPEED_CAUSES]
        sentences.append((f"Scrap rose because {PLAIN[cause]}.", before + against + calc))
    return {"sentences": [{"text": t, "cites": c} for t, c in sentences], "cause": cause,
            "change": "puller_speed" if cause in SPEED_CAUSES else None}
