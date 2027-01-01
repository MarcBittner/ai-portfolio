"""What the page asks for besides the sheet itself, each made on the reader's own connection."""
from .sheet import FACTS, PLAYER, RULES, choose, label, reason, show, status_row, when
from .store import READERS, sql

VERDICT = {
    "other_question": "answers another question",
    "replaced": "replaced by a correction",
    "copy_of_replaced": "a copy of the entry from before the correction",
    "copy": "a copy, counts once with its origin",
    "not_owner": "not the owner of this fact",
    "too_old": "too old to use",
    "counts": "the owner's entry, but the owner has more than one",
}


def claim(source, says, answers, entered, file, received, verdict, used=False):
    return {"source": source, "says": says, "answers": answers, "entered": when(entered), "used": bool(used),
            "verdict": "used on the sheet" if used else verdict, "file": file, "received": when(received)}


def chosen_claims(con, fact):
    out = []
    for c in choose(con, fact):
        says = show(fact, c["value"], c["out_of"], c["unit"])
        if fact == "threes" and c["out_of"]:
            says += f" ({c['value']:g} of {c['out_of']:g})"
        out.append(claim(label(c["source"]), says, RULES["questions"][c["question"]], c["entered"], c["file"],
                         c["received"], VERDICT[c["verdict"]], c["used"]))
    return out


def distance_claims(con):
    rule = FACTS["distance"]
    games = con.execute(sql("distance"), {"player": PLAYER, "owner": rule["owner"], "games": rule["games"]})
    out = []
    for g in games.fetchall():
        answers = f"distance run in the game of {when(g['played']).rsplit(' ', 2)[0]}"
        if g["value"] is None:
            out.append({"source": label(rule["owner"]), "says": "not here yet", "answers": answers, "entered": "",
                        "used": False, "verdict": "the sheet waits for it", "file": "", "received": ""})
        else:
            out.append(claim(label(rule["owner"]), f"{g['value']:.2f} miles", answers, g["played"], g["file"],
                             g["received"], "in, waiting for the fifth game"))
    return out


def status_claims(store, reader):
    out = []
    with store.reader(reader) as con:
        got = con.execute(sql("status"), {"player": PLAYER}).fetchone()
        if got:
            out.append(claim(label("medical_release"), got["word"], "the word released for the room",
                             got["released_at"], got["file"], got["received"], "", used=True))
        if "claim_limit" in READERS[reader]:
            limit = con.execute(sql("limit"), {"player": PLAYER}).fetchone()
            if limit:
                out.append(claim(label("medical_to_coach"), f"at most {limit['minutes']} minutes",
                                 "a limit for the coach", limit["released_at"], limit["file"], limit["received"],
                                 "shown to the coach and the doctor"))
        if "claim_medical" in READERS[reader]:
            for n in con.execute(sql("medical"), {"player": PLAYER}).fetchall():
                out.append(claim(label("treatment_log"), n["note"], "the medical record", n["entered"], n["file"],
                                 n["received"], "shown to the doctor only, decides nothing on the shared sheet"))
    return out


def claims(store, reader, fact):
    """None for a fact that is not a row of the sheet."""
    if fact not in FACTS:
        return None
    if fact == "status":
        with store.reader("scout") as con:
            why = status_row(con)["why"]
        return {"title": FACTS[fact]["title"], "why": why, "claims": status_claims(store, reader)}
    with store.reader("scout") as con:
        if fact == "distance":
            found = distance_claims(con)
            why = f"All {FACTS[fact]['games']} games are needed before a number is shown."
        else:
            found = chosen_claims(con, fact)
            why = reason(fact, choose(con, fact), next((c for c in choose(con, fact) if c["used"]), None))
    return {"title": FACTS[fact]["title"], "why": why, "claims": found}


def preview(store):
    """Before the sheet is made: what each source says, side by side."""
    rows = []
    for fact in FACTS:
        if fact == "status":
            found = status_claims(store, "scout")
        else:
            found = claims(store, "scout", fact)["claims"]
        if fact == "distance":
            here = sum(c["says"] != "not here yet" for c in found)
            says = [{"source": label("cameras"), "value": f"{here} of {len(found)} games in"}]
        else:
            says = [{"source": c["source"], "value": c["says"]} for c in found
                    if c["answers"] != RULES["questions"]["bonus_not_earned"]
                    and c["verdict"] != VERDICT["replaced"]]
        rows.append({"id": fact, "title": FACTS[fact]["title"], "says": says})
    return {"rows": rows}


def rules_for(reader):
    """sources.json, cut down to the facts and sources this reader may see."""
    return {
        "sources": {k: v["label"] for k, v in RULES["sources"].items() if reader in v["who_may_see"]},
        "facts": [f for f in RULES["facts"] if reader in f["who_may_see"]],
        "questions": RULES["questions"],
    }


def sql_that_ran(reader):
    names = ["turn_shared", "choose", "distance", "status"]
    names += {"coach": ["turn_limit", "limit"],
              "doctor": ["turn_limit", "limit", "turn_medical", "medical"]}.get(reader, [])
    return {f"{n}.sql": sql(n) for n in names}
