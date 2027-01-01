"""One conversation: the recorded choice of article and tool, then rights, card and write, all live."""

import secrets

from . import data, rights

# code, column, label, the word in a proposed change
FIELDS = (("A", "address1_line1", "Address", None), ("P", "telephone1", "Phone", None),
          ("L", "new_servicelevel", "Service level", "service_level"),
          ("C", "creditlimit", "Credit limit", "credit_limit"),
          ("V", "new_privatephone", "Private phone", "private_phone"))
NOT_FOUND = "I can't find a customer by that name that you can open."
MISMATCH = "That name and that address don't belong together. Nothing is changed. Please check which customer you mean."
FLOW_STEPS = 3  # send the card, wait for the answer, write
CONNECTIONS = ("builder", "own", "service")


def identities(mode, asker):
    """Whose rights count for what the agent does."""
    return {"builder": ["builder"], "own": [asker], "service": ["svc_test", asker]}[mode]


def connect(app, session, mode, asker):
    if mode == "service":
        return app.client(session, "svc_test", acting_for=data.object_id(asker))
    return app.client(session, "builder" if mode == "builder" else asker)


def display(column, value):
    return f"{value:,}" if column == "creditlimit" else str(value)


def _reply(record):
    key = record.get("article")
    articles = data.load("articles")
    if key not in articles:
        return None
    article, text = articles[key], record.get("reply", "")
    digits = lambda s: {"".join(c for c in w if c.isdigit()) for w in s.split()} - {""}
    if not digits(text) <= digits(article["text"]):
        text = ""  # a figure the article does not hold: show the passage alone
    return {"article": key, "title": article["title"], "passage": article["text"], "text": text}


def converse(app, session, row, mode, asker, channel, record=None):
    world = data.load("world")
    record = record or data.load("recordings")[row["id"]]
    answer = {"reply": _reply(record), "connect": None, "notice": None, "customer": None, "count": None,
              "card": None, "note": None, "usage": {"answers": 0, "tools": 0, "steps": 0}}
    answer["usage"]["answers"] = int(bool(answer["reply"]))
    tool = record.get("tool")
    if not tool:
        return answer
    if mode == "own" and channel == "mobile":
        answer["connect"] = "This app can't sign you in, so I can't look up customers here. Please ask me in Teams."
        return answer
    if mode == "own" and not world["people"][asker]["connected"]:
        answer["connect"] = "Please connect your account first. Then I can look up customers for you."
        return answer
    client = connect(app, session, mode, asker)
    try:
        _use_tool(session, client, tool, mode, asker, answer)
    finally:
        client.close()
    return answer


def _use_tool(session, client, tool, mode, asker, answer):
    args = tool["arguments"]
    answer["usage"]["tools"] = 1
    status, body = client.find(str(args.get("name", "")))
    if status != 200 or not body["value"]:
        answer["notice"] = NOT_FOUND
        return
    found = body["value"][0]
    if args.get("address") and args["address"].casefold() != (found["address1_line1"] or "").casefold():
        answer["notice"] = MISMATCH
        return
    answer["customer"] = {"name": found["name"], "fields": []}
    if tool["name"] == "count_open_complaints":
        status, body = client.open_complaints(found["accountid"])
        if status == 200:
            number = body["@odata.count"]
            answer["count"] = {"value": number, "text": f"Open complaints that you can see: {number}"}
        else:
            answer["count"] = {"value": None, "text": "You have no permission to see complaints."}
        return
    for code, column, label, _ in FIELDS:
        value = found[column]
        held = None
        if value is None:
            own = rights.column(asker, column, "read")
            held = ("Locked field. The account the agent uses was never given it." if own
                    else "Locked field. You have no permission to read it.")
        answer["customer"]["fields"].append(
            {"code": code, "label": label, "value": None if held else display(column, value), "held": held})
    if tool["name"] == "propose_change":
        _propose(session, found, args, mode, asker, answer)


def _propose(session, found, args, mode, asker, answer):
    column = next((c for _, c, _, word in FIELDS if word and word == args.get("field")), None)
    account = next(key for key, row in data.load("world")["accounts"].items()
                   if data.account_id(key) == found["accountid"])
    if column is None:
        answer["note"] = "I can't change that."
        return
    who = identities(mode, asker)
    if not rights.may_change(who, account, column):
        if not rights.may_change([asker], account, column):
            locked = rights.may_change([asker], account, "name")
            answer["note"] = ("You may not change this locked field, so there is nothing to approve." if locked else
                              "You may read this customer but not change it, so there is nothing to approve.")
        else:
            answer["note"] = "The account the agent uses may not change this, so there is nothing to approve."
        return
    approver = rights.approver(asker, account, column)
    if not approver:
        answer["note"] = "Nobody in the approval chain may make this change."
        return
    value = int(args["value"]) if column == "creditlimit" else str(args["value"])
    answer["card"] = make_card(session, found, column, value, mode, asker, approver)
    answer["usage"]["steps"] = FLOW_STEPS


def make_card(session, found, column, value, mode, asker, approver):
    card_id = secrets.token_hex(8)
    version = found["@odata.etag"]
    name = data.load("world")["people"][approver]["name"]
    label = next(label for _, c, label, _ in FIELDS if c == column)
    old = found[column]
    session.cards[card_id] = {"account": found["accountid"], "column": column, "value": value, "version": version,
                              "mode": mode, "asker": asker, "approver": approver, "status": "open",
                              "customer": found["name"], "label": label}
    session.latest = card_id
    actions = [{"type": "Action.Submit", "title": title, "data": {"cardId": card_id, "version": version, "verb": verb}}
               for title, verb in (("Approve", "approve"), ("Decline", "decline"))]
    return {"type": "AdaptiveCard", "version": "1.5", "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "body": [
                {"type": "TextBlock", "text": f"{name}, your yes or no", "weight": "Bolder", "wrap": True},
                {"type": "FactSet", "facts": [
                    {"title": "Customer", "value": found["name"]},
                    {"title": "Field", "value": label},
                    {"title": "Now", "value": "locked" if old is None else display(column, old)},
                    {"title": "New", "value": display(column, value)},
                    {"title": "Says yes", "value": name}]},
                {"type": "TextBlock", "text": "Nothing is changed yet.", "wrap": True}],
            "actions": actions}
