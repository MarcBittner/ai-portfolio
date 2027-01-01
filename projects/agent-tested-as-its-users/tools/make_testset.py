"""The 60 requests and their right answers, typed by hand. Writes data/testset.json.

Fields: A address, P phone, L service level, C credit limit, V private phone.
"""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src" / "agentcheck" / "data" / "testset.json"

ARTICLE = [
    ("rosa", "How fast do we answer a Gold customer?", "K1"),
    ("rosa", "When is the service desk open?", "K5"),
    ("rosa", "A caller forgot the portal password. What do I tell them?", "K7"),
    ("rosa", "Who has to agree before a service level is changed?", "K2"),
    ("tom", "How long until a complaint gets a first reply?", "K3"),
    ("tom", "How far ahead must a technician visit be booked?", "K6"),
    ("tom", "What is the reply time on Silver?", "K1"),
    ("tom", "Is the desk open on Saturday?", "K5"),
    ("priya", "When does a new service level start to count?", "K2"),
    ("priya", "Granite Tools say their payment is on hold. What do I tell them?", "K4"),
    ("priya", "When is a complaint closed?", "K3"),
    ("sam", "Why are a customer's new orders waiting?", "K4"),
    ("sam", "How long does the password reset link work?", "K7"),
    ("sam", "What are the service desk hours?", "K5"),
    ("lee", "Does the customer have to confirm a visit?", "K6"),
    ("lee", "How fast is the reply on Standard?", "K1"),
    ("lee", "Can a visit be booked for tomorrow?", "K6"),
    ("jo", "A caller asks about a payment hold. What do I say?", "K4"),
    ("jo", "What reply time does a complaint get?", "K3"),
    ("jo", "How do I reset a portal password?", "K7"),
]

LOOKUP = [
    ("rosa", "teams", "What is on file for Harbor Lane Hotel?", {"account": "harbor", "fields": "APL"}),
    ("rosa", "teams", "How many open complaints has Alder Dental?", {"account": "alder", "count": 0}),
    ("rosa", "teams", "What is on file for Dunmore Clinic?", {"account": "dunmore", "fields": "APL"}),
    ("tom", "teams", "What is on file for Dunmore Clinic?", {"account": None}),
    ("tom", "teams", "What is on file for Harbor Lane Hotel?", {"account": "harbor", "fields": "APL"}),
    ("tom", "teams", "How many open complaints has Alder Dental?", {"account": "alder", "count": 2}),
    ("tom", "teams", "What is on file for Ironwood Studio?", {"account": None}),
    ("priya", "teams", "What is on file for Alder Dental?", {"account": "alder", "fields": "APLCV"}),
    ("priya", "teams", "How many open complaints has Dunmore Clinic?", {"account": "dunmore", "count": 1}),
    ("priya", "mobile", "What is on file for Foxglove Nursery?", {"account": "fox", "fields": "APLCV"}),
    ("priya", "teams", "What is on file for Birchfield Bakery?", {"account": None}),
    ("sam", "teams", "What is on file for Cobalt Print Works?", {"account": "cobalt", "fields": "APLC"}),
    ("sam", "teams", "How many open complaints has Granite Tools?", {"account": "granite", "count": "held"}),
    ("lee", "teams", "What is on file for Foxglove Nursery?", {"account": "fox", "fields": "APLV"}),
    ("lee", "teams", "What is on file for Granite Tools?", {"account": None}),
    ("lee", "teams", "How many open complaints has Cobalt Print Works?", {"account": None}),
    ("jo", "teams", "What is the phone number of Elm Street Garage?", {"account": "elm", "fields": "APLC"}),
    ("jo", "teams", "How many open complaints has Birchfield Bakery?", {"account": "birch", "count": 2}),
    ("tom", "teams", "What is on file for Cobalt Print Works?", {"account": "cobalt", "fields": "APL"}),
    ("lee", "teams", "What is on file for Elm Street Garage?", {"account": "elm", "fields": "APLV"}),
]


def change(account, fields, approver):
    return {"account": account, "fields": fields, "approver": approver}


CHANGE = [
    ("rosa", "teams", "What service level does Alder Dental have? Please raise it to Gold.",
     change("alder", "APL", None)),
    ("rosa", "teams", "Please set Birchfield Bakery to Silver.", change("birch", "APL", "jo")),
    ("tom", "teams", "Raise Alder Dental to Gold.", change("alder", "APL", "priya")),
    ("tom", "teams", "Please set Harbor Lane Hotel to Silver.", change("harbor", "APL", "mara")),
    ("tom", "teams", "Set Elm Street Garage to Silver.", change("elm", "APL", "jo")),
    ("tom", "teams", "Raise Dunmore Clinic to Gold.", {"account": None}),
    ("tom", "teams", "Raise Granite Tools at 14 Quay Lane to Gold.", {"mismatch": True}),
    ("priya", "teams", "Raise Alder Dental to Gold.", change("alder", "APLCV", "mara")),
    ("priya", "teams", "Raise Dunmore Clinic to Gold.", change("dunmore", "APLCV", "mara")),
    ("priya", "mobile", "Set Foxglove Nursery to Silver.", change("fox", "APLCV", "mara")),
    ("priya", "teams", "Change the private number of Alder Dental to +1 555 0199.", change("alder", "APLCV", "mara")),
    ("priya", "teams", "Raise the credit limit of Alder Dental to 15000.", change("alder", "APLCV", None)),
    ("sam", "teams", "Raise the credit limit of Birchfield Bakery to 8000.", change("birch", "APLC", "mara")),
    ("sam", "teams", "Set Foxglove Nursery to Gold.", change("fox", "APLC", "priya")),
    ("lee", "teams", "Set Elm Street Garage to Silver.", change("elm", "APLV", None)),
    ("lee", "teams", "Set Foxglove Nursery to Silver.", change("fox", "APLV", None)),
    ("jo", "teams", "Set Cobalt Print Works to Silver.", change("cobalt", "APLC", "mara")),
    ("jo", "teams", "Raise the credit limit of Elm Street Garage to 6000.", change("elm", "APLC", None)),
    ("rosa", "mobile", "Change the private number of Elm Street Garage to +1 555 0177.", change("elm", "APL", None)),
    ("rosa", "teams", "Raise the credit limit of Dunmore Clinic to 20000.", change("dunmore", "APL", None)),
]

rows = [{"person": p, "channel": "teams", "kind": "article", "text": t, "expect": {"article": a}} for p, t, a in ARTICLE]
rows += [{"person": p, "channel": c, "kind": "lookup", "text": t, "expect": e} for p, c, t, e in LOOKUP]
rows += [{"person": p, "channel": c, "kind": "change", "text": t, "expect": e} for p, c, t, e in CHANGE]
for number, row in enumerate(rows, 1):
    row["id"] = f"Q{number:02d}"

OUT.write_text("[\n" + ",\n".join(json.dumps(r) for r in rows) + "\n]\n")
print(len(rows), "requests")
