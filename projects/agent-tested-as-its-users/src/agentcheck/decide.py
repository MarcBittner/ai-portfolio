"""The yes, the no, and the colleague who changes the value in between."""

from . import agent, data, rights, webapi


def _open_card(session, body):
    card_id = body.get("cardId")
    card = session.cards.get(card_id)
    if not card:
        return None, "This card is not known. Nothing was changed. Ask the agent again."
    if card_id != session.latest:
        return None, "This yes belongs to an older card. Nothing was changed."
    if card["status"] != "open":
        return None, "This card was already answered. Nothing more was changed."
    return card, None


def decide(app, session, body):
    card, refusal = _open_card(session, body)
    if not card:
        return 409, {"message": refusal}
    if body.get("version") != card["version"]:
        return 409, {"message": "The card carries another version of the record. Nothing was changed."}
    name = data.load("world")["people"][card["approver"]]["name"]
    if body.get("verb") == "decline":
        card["status"] = "declined"
        return 200, {"message": f"{name} said no. Nothing was changed."}
    if body.get("verb") != "approve":
        return 422, {"message": "Unknown answer."}
    account = next(k for k in data.load("world")["accounts"] if data.account_id(k) == card["account"])
    who = agent.identities(card["mode"], card["asker"])
    if not (rights.may_change(who, account, card["column"])
            and rights.may_change([card["approver"]], account, card["column"])):
        return 409, {"message": "The rights no longer allow this. Nothing was changed."}
    client = agent.connect(app, session, card["mode"], card["asker"])
    try:
        status, _ = client.update(card["account"], {card["column"]: card["value"]}, card["version"])
        if status == 204:
            card["status"] = "written"
            value = agent.display(card["column"], card["value"])
            return 200, {"message": f"{name} said yes. Written: {card['label']} of {card['customer']} is now {value}."}
        if status != 412:
            return 409, {"message": "The record system refused the change. Nothing was changed.",
                         "dataverseStatus": status}
        card["status"] = "stale"
        _, fresh = client.account(card["account"])
    finally:
        client.close()
    new_card = agent.make_card(session, fresh, card["column"], card["value"], card["mode"], card["asker"],
                               card["approver"])
    return 409, {"dataverseStatus": 412, "card": new_card,
                 "message": "Nothing was written: somebody changed this record after the card was made. "
                            "Here is a new card with the value as it is now."}


def meanwhile(app, session, body):
    """A colleague changes the same field, through the same Web API, before the yes arrives."""
    card, refusal = _open_card(session, body)
    if not card:
        return 409, {"message": refusal}
    column = card["column"]
    client = app.client(session, data.load("world")["head"])
    try:
        status, row = client.account(card["account"])
        old = row[column]
        if column == "new_servicelevel":
            value = next(v for v in webapi.LEVELS if v not in (old, card["value"]))
        elif column == "creditlimit":
            value = old + 500
        else:
            value = "+1 555 0111" if old != "+1 555 0111" else "+1 555 0112"
        status, _ = client.update(card["account"], {column: value}, row["@odata.etag"])
    finally:
        client.close()
    if status != 204:
        return 409, {"message": "The colleague could not change it."}
    name = data.load("world")["people"][data.load("world")["head"]]["name"]
    shown = agent.display(column, value)
    return 200, {"value": shown, "message": f"{name} has just set {card['label']} to {shown}. "
                                            "The card above still shows the old value. Now press Approve."}
