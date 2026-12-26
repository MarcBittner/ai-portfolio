"""Ten invented orders, each with game API pulls in the shape the games return them."""
from datetime import UTC, datetime

NOW = "2026-12-20T18:00:00Z"

RAIDS = {
    1541433876: "Salvation's Edge",
    4179289725: "Crota's End",
    1374392663: "King's Fall",
    3881495763: "Vault of Glass",
    2122313384: "Last Wish",
}
SALVATION, CROTA, KINGS, VAULT, WISH = RAIDS

TITAN = {"id": "2305843009400000101", "name": "Titan"}
HUNTER = {"id": "2305843009400000202", "name": "Hunter"}
WARLOCK = {"id": "2305843009400000303", "name": "Warlock"}


def _basic(value, shown=None):
    return {"basic": {"value": float(value), "displayValue": shown or str(value)}}


def _raids(*runs):
    """runs: (character, raid id, start, minutes, completed, from the start)"""
    characters, reports = {}, {}
    for n, (who, raid, start, minutes, completed, fresh) in enumerate(runs):
        instance = str(15200000000 + raid % 100000 * 100 + n)
        reply = characters.setdefault(who["id"], {"Response": {"activities": []}, "ErrorCode": 1,
                                                  "ErrorStatus": "Success"})
        reply["Response"]["activities"].append({
            "period": start,
            "activityDetails": {"referenceId": raid, "instanceId": instance, "mode": 4},
            "values": {"completed": _basic(int(completed), "Yes" if completed else "No"),
                       "activityDurationSeconds": _basic(minutes * 60, f"{minutes}m")}})
        reports[instance] = {"activityWasStartedFromBeginning": fresh}
    return {"characters": characters, "reports": reports}


def _keys(*runs):
    """runs: (dungeon, level, completed at, in time)"""
    def ms(text):
        return int(datetime.fromisoformat(text).astimezone(UTC).timestamp() * 1000)
    return {"current_period": {"period": {"id": 1042}, "best_runs": [
        {"dungeon": {"name": name}, "keystone_level": level, "completed_timestamp": ms(at),
         "duration": 1_800_000, "is_completed_within_time": timed} for name, level, at, timed in runs]}}


def _camos(shots):
    guns = ["XM4", "AK-74", "AMES 85", "GPR 91", "Model L", "Goblin Mk2", "C9", "KSV", "Tanto .22", "PP-919"]
    return {"log": [{"item": f"{gun} gold camo", "at": f"2026-12-{17 + i // 4}T{19 + i % 4}:30:00Z",
                     "screenshot": "checked" if ok else "missing"} for i, (gun, ok) in enumerate(zip(guns, shots))]}


PRIVATE = {"Response": {}, "ErrorCode": 1665, "ErrorStatus": "DestinyPrivacyRestriction",
           "Message": "The user has chosen for this data to be private."}


def _order(id, game, title, unit, target, minutes, placed, promised, sessions, pro_log, question, pull, **more):
    return {"id": id, "game": game, "title": title, "unit": unit, "target": target, "run_minutes": minutes,
            "placed": placed, "promised": promised, "sessions": sessions, "pro_log": pro_log, "question": question,
            "now": NOW, "characters": [], "from_start": False, "weekly_loot": False, "this_reset": False,
            "timed": False, "activity_id": None, "min_key": None, "pulls": [{"at": "2026-12-20T17:50:00Z", "body": pull}],
            "opened": None} | more


_vault_first = (TITAN, VAULT, "2026-12-17T20:00:00Z", 55, True, True)

ORDERS = [
    _order("A-1042", "d2", "Salvation's Edge, 3 full clears", "full clear", 3, 90,
           "2026-12-17T12:00:00Z", "2026-12-22T17:00:00Z", [["2026-12-21T20:00:00Z", "2026-12-21T23:00:00Z"]], 3,
           "hey is my raid order finished? didn't see all 3 in my triumphs",
           _raids((TITAN, SALVATION, "2026-12-16T21:00:00Z", 88, True, True),
                  (TITAN, SALVATION, "2026-12-17T20:05:00Z", 84, True, True),
                  (TITAN, KINGS, "2026-12-18T20:10:00Z", 66, True, True),
                  (TITAN, SALVATION, "2026-12-18T22:00:00Z", 21, True, False),
                  (TITAN, SALVATION, "2026-12-19T19:30:00Z", 86, True, True),
                  (TITAN, SALVATION, "2026-12-19T21:20:00Z", 35, False, True)),
           characters=[TITAN], activity_id=SALVATION, from_start=True),
    _order("A-1038", "d2", "King's Fall, 3 loot clears on Hunter", "loot clear", 3, 70,
           "2026-12-13T10:00:00Z", "2026-12-22T12:00:00Z",
           [["2026-12-21T18:00:00Z", "2026-12-21T21:00:00Z"], ["2026-12-22T19:00:00Z", "2026-12-22T22:00:00Z"]], 3,
           "will I have all three before Tuesday lunch?",
           _raids((HUNTER, KINGS, "2026-12-14T19:00:00Z", 68, True, True),
                  (HUNTER, KINGS, "2026-12-16T19:00:00Z", 71, True, True),
                  (HUNTER, KINGS, "2026-12-19T15:00:00Z", 64, True, True)),
           characters=[HUNTER], activity_id=KINGS, weekly_loot=True),
    _order("W-2214", "wow", "Great Vault, 8 keys at +10", "key", 8, 40,
           "2026-12-16T10:00:00Z", "2026-12-22T15:00:00Z", [["2026-12-20T20:00:00Z", "2026-12-20T21:30:00Z"]], 4,
           "are we still good for the vault this week?",
           _keys(("The Dawnbreaker", 10, "2026-12-17T20:40:00Z", True),
                 ("Ara-Kara, City of Echoes", 11, "2026-12-17T21:30:00Z", True),
                 ("Priory of the Sacred Flame", 10, "2026-12-18T20:15:00Z", False),
                 ("Operation: Floodgate", 10, "2026-12-18T21:10:00Z", True)),
           min_key=10, this_reset=True),
    _order("A-1051", "d2", "Vault of Glass, 4 full clears", "full clear", 4, 60,
           "2026-12-17T09:00:00Z", "2026-12-21T23:00:00Z",
           [["2026-12-18T20:00:00Z", "2026-12-18T22:00:00Z"], ["2026-12-21T20:00:00Z", "2026-12-21T21:30:00Z"]], 3,
           "how many clears am I at?", _raids(_vault_first),
           characters=[TITAN], activity_id=VAULT, from_start=True,
           pulls=[{"at": "2026-12-18T12:00:00Z", "body": _raids(_vault_first)},
                  {"at": "2026-12-20T17:50:00Z", "body": PRIVATE}],
           opened=_raids(_vault_first,
                         (TITAN, VAULT, "2026-12-18T20:02:00Z", 54, True, True),
                         (TITAN, VAULT, "2026-12-18T21:01:00Z", 57, True, True))),
    _order("A-1040", "d2", "Last Wish, 2 full clears on Titan", "full clear", 2, 75,
           "2026-12-18T08:00:00Z", "2026-12-20T23:30:00Z", [["2026-12-19T19:00:00Z", "2026-12-19T21:00:00Z"]], 2,
           "is my titan done?",
           _raids((TITAN, WISH, "2026-12-18T19:00:00Z", 72, True, True),
                  (WARLOCK, WISH, "2026-12-19T19:10:00Z", 74, True, True)),
           characters=[TITAN], activity_id=WISH, from_start=True),
    _order("W-2210", "wow", "Great Vault, 8 keys at +10", "key", 8, 40,
           "2026-12-16T10:00:00Z", "2026-12-22T15:00:00Z", [["2026-12-20T19:00:00Z", "2026-12-20T21:00:00Z"]], 6,
           "how many keys do we have left?",
           _keys(("The Dawnbreaker", 10, "2026-12-17T19:40:00Z", True),
                 ("Ara-Kara, City of Echoes", 10, "2026-12-17T20:30:00Z", True),
                 ("Eco-Dome Al'dani", 8, "2026-12-17T21:20:00Z", True),
                 ("Halls of Atonement", 12, "2026-12-18T20:15:00Z", True),
                 ("Operation: Floodgate", 10, "2026-12-18T21:10:00Z", True),
                 ("Tazavesh: Streets of Wonder", 11, "2026-12-19T18:50:00Z", True)),
           min_key=10, this_reset=True),
    _order("C-3307", "cod", "10 gold weapon camos", "camo", 10, 30,
           "2026-12-17T10:00:00Z", "2026-12-21T12:00:00Z", [["2026-12-20T18:30:00Z", "2026-12-20T20:00:00Z"]], 10,
           "pro says all 10 camos are done, can you confirm?",
           _camos([True, True, True, False, True, True, True, True, True, False])),
    _order("A-1047", "d2", "Crota's End, 4 full clears", "full clear", 4, 50,
           "2026-12-18T09:00:00Z", "2026-12-22T17:00:00Z",
           [["2026-12-20T19:00:00Z", "2026-12-20T20:00:00Z"], ["2026-12-21T19:00:00Z", "2026-12-21T21:00:00Z"]], 2,
           "what's left on my order?",
           _raids((WARLOCK, CROTA, "2026-12-18T19:00:00Z", 47, True, True),
                  (WARLOCK, CROTA, "2026-12-19T20:00:00Z", 49, True, True)),
           characters=[WARLOCK], activity_id=CROTA, from_start=True),
    _order("A-1029", "d2", "Vault of Glass, 1 full clear", "full clear", 1, 60,
           "2026-12-19T09:00:00Z", "2026-12-21T23:00:00Z", [["2026-12-19T20:00:00Z", "2026-12-19T22:00:00Z"]], 1,
           "all done?", _raids((HUNTER, VAULT, "2026-12-19T20:05:00Z", 52, True, True)),
           characters=[HUNTER], activity_id=VAULT, from_start=True),
    _order("W-2198", "wow", "One +12 key in time", "key", 1, 40,
           "2026-12-18T09:00:00Z", "2026-12-21T22:00:00Z", [["2026-12-19T18:00:00Z", "2026-12-19T19:00:00Z"]], 1,
           "did we time the 12?", _keys(("Halls of Atonement", 12, "2026-12-19T18:36:00Z", True)),
           min_key=12, timed=True),
]
