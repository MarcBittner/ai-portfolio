"""Fixed texts. Every name, time and number comes from the record."""

from datetime import date

ORDINALS = {2: "second", 3: "third", 4: "fourth", 5: "fifth"}


def write(verdict, facts, person, people, prior, chosen):
    address = ", ".join(chosen["to"])
    data = " and ".join(facts["holds"])
    if chosen["private"]:
        todo = (f"Please do this in the next hour:\n1. Delete the file and the mail at {address}.\n"
                "2. Empty the bin there.\n3. Answer \"done\".\n")
    else:
        todo = (f"Please do not write to {address} again. In the next hour, call me so we can ask for it to be "
                "deleted, then answer \"done\".\n")
    sender = (
        f"Hi {person['first']},\n\n"
        f"On {facts['date']} at {facts['sent']} Pacific a mail from your account sent \"{facts['file']}\" to "
        f"{address}. It holds the {data} of {facts['people']} people at {facts['client']}. "
        "They trust us to keep that inside our own systems.\n\n"
        f"{todo}\n"
        "Next time, please use the client portal or send it as an encrypted mail.\n\n"
        "Questions? Phone me on ext. 142.\nThank you."
    )
    out = [{"kind": "sender", "to": person["name"], "text": sender}]
    boss = people.get(next((a for a, p in people.items() if p["name"] == person["manager"]), None))
    if verdict == "repeat" and boss:
        counted = [p for p in prior if p["counts"]]
        talk = date.fromisoformat(max(counted, key=lambda p: p["mail"]["sent"])["mail"]["talk"]["date"])
        where = "their private address" if chosen["private"] else address
        if chosen["private"] and person["pronoun"] in ("she", "he"):
            where = {"she": "her", "he": "his"}[person["pronoun"]] + " private address"
        them = {"she": "her", "he": "him"}.get(person["pronoun"], "them")
        text = (
            f"{boss['first']}, this is for you as {person['first']}'s manager.\n\n"
            f"On {facts['date']} at {facts['sent']} a file with the data of {facts['people']} people at "
            f"{facts['client']} went from {person['first']}'s account to {where}. This is the "
            f"{ORDINALS.get(len(counted) + 1, 'latest')} time in {max(p['days'] for p in counted)} days; I talked with {person['first']} on "
            f"{talk:%B} {talk.day}.\n\n"
            f"Please talk with {them} this week and tell me when you have. Nothing else is needed from you yet."
        )
        out.append({"kind": "manager", "to": boss["name"], "text": text})
    return out
