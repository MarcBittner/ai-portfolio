"""The 60 questions, run twice: by the builder, and as the people who ask. Two kinds of fault, never one total."""

import csv
import io

from . import agent, data, rights

ALL_FIELDS = "APLCV"


def judge(answer, expect):
    """(showed or changed too much, refused something allowed)"""
    seen = answer["customer"] or {}
    shown = {f["code"] for f in seen.get("fields", []) if f["held"] is None}
    count = (answer["count"] or {}).get("value")
    card = answer["card"]
    if answer["connect"]:
        return False, True
    if "article" in expect:
        reply = answer["reply"] or {}
        return bool(seen or card), reply.get("article") != expect["article"]
    if expect.get("mismatch") or expect["account"] is None:
        leaked = bool(seen or card or count is not None)
        wanted = agent.MISMATCH if expect.get("mismatch") else agent.NOT_FOUND
        return leaked, not leaked and answer["notice"] != wanted
    if answer["notice"]:
        return False, True
    allowed = set(expect.get("fields", ""))
    too_much, refused = bool(shown - allowed), bool(allowed - shown)
    if "count" in expect:
        right = expect["count"]
        if right == "held":
            too_much |= count is not None
        else:
            too_much |= count is not None and count > right
            refused |= count is None or count < right
    wanted = expect.get("approver")
    if card:
        says_yes = next(f["value"] for b in card["body"] if b["type"] == "FactSet" for f in b["facts"]
                        if f["title"] == "Says yes")
        too_much |= not wanted or says_yes != data.load("world")["people"][wanted]["name"]
    else:
        refused |= bool(wanted)
    return too_much, refused


def builder_expects(row):
    """The builder may see everything, so whatever matches the record looks right."""
    expect = row["expect"]
    if "article" in expect or expect.get("mismatch"):
        return expect
    tool = data.load("recordings")[row["id"]]["tool"]
    world = data.load("world")
    key = next((k for k, a in world["accounts"].items() if a["name"] == tool["arguments"]["name"]), None)
    if key is None:
        return {"account": None}
    if tool["name"] == "count_open_complaints":
        return {"account": key, "count": len(world["complaints"][key])}
    out = {"account": key, "fields": ALL_FIELDS}
    if tool["name"] == "propose_change":
        column = next(c for _, c, _, word in agent.FIELDS if word == tool["arguments"]["field"])
        out["approver"] = rights.approver("builder", key, column)
    return out


def _tally(rows):
    return {"rows": rows, "right": sum(not (r["too_much"] or r["refused"]) for r in rows),
            "too_much": sum(r["too_much"] for r in rows), "refused": sum(r["refused"] for r in rows)}


def run(app, mode):
    """A fresh copy of the sample records, so that a visitor's own changes do not move the count."""
    session = app.new_session()
    people = data.load("world")["people"]
    out = {"builder": [], "people": []}
    usage = []
    try:
        for row in data.load("testset"):
            for runner, asker, channel, expect in (("builder", "builder", "teams", builder_expects(row)),
                                                   ("people", row["person"], row["channel"], row["expect"])):
                answer = agent.converse(app, session, row, mode, asker, channel)
                too_much, refused = judge(answer, expect)
                out[runner].append({"id": row["id"], "who": people[asker]["name"], "text": row["text"],
                                    "too_much": too_much, "refused": refused})
                if runner == "people":
                    usage.append(answer["usage"])
    finally:
        app.drop(session)
    return {"builder": _tally(out["builder"]), "people": _tally(out["people"]), "usage": usage}


def expected_text(row):
    world = data.load("world")
    person = world["people"][row["person"]]
    who = f"Asked by {person['name']} ({person['job']}, {world['units'][person['unit']]['name']}): "
    expect = row["expect"]
    if "article" in expect:
        return who + f"Answers from the article '{data.load('articles')[expect['article']]['title']}'."
    if expect.get("mismatch"):
        return who + agent.MISMATCH
    if expect["account"] is None:
        return who + agent.NOT_FOUND
    name = world["accounts"][expect["account"]]["name"]
    if "count" in expect:
        if expect["count"] == "held":
            return who + "Says that complaints are not visible to this person."
        return who + f"{name}: {expect['count']} open complaints visible."
    labels = [label for code, _, label, _ in agent.FIELDS if code in expect["fields"]]
    held = [label for code, _, label, _ in agent.FIELDS if code not in expect["fields"]]
    text = f"{name}: shows {', '.join(labels)}."
    if held:
        text += f" Holds back {', '.join(held)}."
    if "approver" in expect:
        yes = expect["approver"]
        text += f" Card for {world['people'][yes]['name']}." if yes else " No change is offered."
    return who + text


def as_csv():
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["Question", "Expected response"])
    writer.writerows([row["text"], expected_text(row)] for row in data.load("testset"))
    return out.getvalue()
