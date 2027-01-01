"""Puts day one right in the EHR: cancel where the note sits, then file where the clinic says it belongs."""
from .ehr import Ehr, cancel_message, file_message
from .engine import CHOICES, LABELS, Settings, replay, verdict


def _again(day: dict, rec: str) -> str:
    """The document number of the new filing. The EHR has seen the first one, and no other recording may carry this one."""
    taken, n = {r["id"] for r in day["recordings"]}, 1
    while f"{rec}-R{n}" in taken:
        n += 1
    return f"{rec}-R{n}"


def plan(day: dict, day_one: Settings) -> dict:
    texts = {r["id"]: r["note"] for r in day["recordings"]}
    messages, by_hand = [], []
    # Notes in another patient's chart come out first.
    urgent = {"wrong_patient": 0, "wrong_visit": 1}
    for n in sorted(replay(day, day_one)["notes"], key=lambda n: urgent.get(n["outcome"], 2)):
        home = n["belongs"]
        if not home or n["outcome"] in ("right", "unchecked"):
            continue
        wrong = n["landed"] is not None
        if wrong and n["signed"]:
            by_hand.append({"id": n["id"], "sits": n["landed"]["number"], "belongs": home["number"],
                            "privacy": n["outcome"] == "wrong_patient"})
            continue
        cancel = f"{n['id']}-T11"
        if wrong:
            at = n["landed"]
            messages.append({"id": cancel, "event": "T11", "note": n["id"], "after": "", "visit": at["number"],
                             "what": f"Cancel note {n['id']} on visit {at['number']}",
                             "text": cancel_message(cancel, n["id"], at["mrn"], n["sent"], n["ended"])})
        again = _again(day, n["id"])
        messages.append({"id": f"{again}-T02", "event": "T02", "note": n["id"], "after": cancel if wrong else "", "visit": home["number"],
                         "what": f"File note {n['id']} on visit {home['number']}",
                         "text": file_message(f"{again}-T02", again, home["mrn"], home["number"], n["clinician"], texts[n["id"]], n["ended"])})
    return {"messages": messages, "by_hand": by_hand}


def send(day: dict, day_one: Settings, delivered: list[str], confirmed: list[str], drop_at: int | None) -> dict:
    """Sends what has no answer yet. `delivered` is what the EHR has applied, `confirmed` what we have an answer for."""
    todo = plan(day, day_one)
    first = replay(day, day_one)
    signed = {r["id"]: r["signed"] for r in day["recordings"]}
    hospital = Ehr(day["visits"])
    for n in first["notes"]:
        if n["message"]:
            hospital.receive(n["message"], signed[n["id"]])
    state = {m["id"]: {"status": "waiting", "ack": ""} for m in todo["messages"]}
    done, known = [], set(confirmed)
    for m in todo["messages"]:
        if m["id"] in set(delivered):
            code, text = hospital.receive(m["text"])
            done.append(m["id"])
            state[m["id"]] = {"status": "unknown", "ack": "no answer came back"}
            if m["id"] in known:
                state[m["id"]] = {"status": "confirmed" if code == "AA" else "refused", "ack": f"{code} {text}"}
    stopped = False
    for i, m in enumerate(todo["messages"], 1):
        now = state[m["id"]]
        if now["status"] in ("confirmed", "refused"):
            continue
        if m["after"] and state[m["after"]]["status"] != "confirmed":
            now["ack"] = "not sent, its cancel has no yes"
            continue
        code, text = hospital.receive(m["text"])
        if m["id"] not in done:
            done.append(m["id"])
            if i == drop_at:
                now |= {"status": "unknown", "ack": "no answer came back"}
                stopped = True
                break
        now |= {"status": "confirmed" if code == "AA" else "refused", "ack": f"{code} {text}"}
    counts = {s: sum(x["status"] == s for x in state.values()) for s in ("confirmed", "unknown", "waiting", "refused")}
    return {"messages": [m | state[m["id"]] for m in todo["messages"]], "by_hand": todo["by_hand"], "stopped": stopped, "counts": counts,
            "delivered": done, "confirmed": [k for k, v in state.items() if v["status"] in ("confirmed", "refused")],
            "charts": _charts(day, hospital)}


def _charts(day: dict, hospital: Ehr) -> dict:
    """Counts the notes from what the EHR holds, not from what was sent."""
    out = {"right": 0, "wrong": 0, "double": 0, "missing": 0}
    for rec, home in day["truth"].items():
        if not any(r["id"] == rec for r in day["recordings"]):
            continue
        sits = [d["visit"]["number"] for doc, d in hospital.docs.items() if doc in (rec, _again(day, rec)) and not d["cancelled"]]
        kind = "missing" if not sits else "double" if len(sits) > 1 else "right" if sits[0] == home["number"] else "wrong"
        out[kind] += 1
    return out


def _n(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def handover(day: dict, day_one: Settings, now: Settings, limit: int, delivered: list[str], confirmed: list[str]) -> str:
    first, again = replay(day, day_one), replay(day, now)
    fixed = _status(day, day_one, delivered, confirmed)
    c, d, v = first["counts"], again["counts"], verdict(again, limit)
    lines = ["NOTE FOR THE CLINIC LEAD", "",
             f"On day one {_n(first['total'], 'note was', 'notes were')} recorded. {c['right']} reached the right visit.",
             f"{_n(c['wrong_patient'], 'note was', 'notes were')} filed in another patient's chart. "
             f"{_n(c['wrong_visit'], 'note was', 'notes were')} filed on the wrong visit of the right patient.",
             f"{_n(c['held'] + c['refused'], 'note', 'notes')} did not reach the chart."]
    if c["unchecked"]:
        lines.append(f"{_n(c['unchecked'], 'note is', 'notes are')} not on your visit list, so nobody has checked them.")
    if c["wrong_patient"]:
        seen = ", ".join(n["landed"]["number"] for n in first["notes"] if n["outcome"] == "wrong_patient")
        lines.append(f"Please tell your privacy officer about the charts of these visits: {seen}. "
                     "People may have read the notes there, and a correction does not undo that.")
    left = len(fixed["messages"]) - fixed["counts"]["confirmed"]
    lines.append(f"Repair: {_n(fixed['counts']['confirmed'], 'message', 'messages')} confirmed by the EHR, {left} still to send.")
    lines += [f"Note {h['id']} is signed, so a message cannot move it. Health records must correct it: it sits on visit {h['sits']} "
              f"and belongs on visit {h['belongs']}." for h in fixed["by_hand"]]
    lines += ["", f"Next clinic day: {'GO' if v['go'] else 'HOLD'}.", *v["reasons"],
              f"With the setup below, day one replays as: {d['right']} right, {d['wrong_patient'] + d['wrong_visit']} misfiled, "
              f"{d['refused']} refused, {d['held']} held for a person.",
              "This is one day of evidence. Check the next day's notes the same way.", "", "SITE SETUP SHEET", ""]
    for key, label in LABELS.items():
        old, new = getattr(day_one, key), getattr(now, key)
        text = CHOICES[key].get(new, f"{new} minutes")
        lines.append(f"{label}: {text}" + (f" (day one: {CHOICES[key].get(old, f'{old} minutes')})" if old != new else ""))
    lines.append(f"Notes the clinic can file by hand in a day: {limit}")
    return "\n".join(lines)


def _status(day: dict, day_one: Settings, delivered: list[str], confirmed: list[str]) -> dict:
    """The repair as it stands, without sending anything more."""
    messages = plan(day, day_one)
    ids = {m["id"] for m in messages["messages"]}
    return messages | {"counts": {"confirmed": len(ids & set(delivered) & set(confirmed))}}
