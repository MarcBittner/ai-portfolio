import os
from datetime import date, timedelta
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

SCHEMA = Path(__file__).with_name("schema.sql").read_text()

# position, name, owner, SLA days, file item needed to leave, what starts it
STAGES = [
    (1, "Onboarding", "Client success", 3, "Policy", "Client signs"),
    (2, "Inspection", "Adjuster", 7, "Loss photos", "Policy received"),
    (3, "Estimate", "Estimator", 10, "Estimate", "Inspection photos uploaded"),
    (4, "Submission", "Adjuster", 5, "Proof of loss", "Estimate approved"),
    (5, "Carrier review", "Adjuster", 30, "Carrier response", "Claim package sent"),
    (6, "Negotiation", "Attorney and adjuster", 45, "Settlement letter", "Carrier answers"),
    (7, "Settled", "Accounting", 0, None, "Settlement agreed"),
]

ADJUSTERS = [("R. Okafor", "North pod", 1), ("T. Lindqvist", "North pod", 2), ("M. Haddad", "South pod", 1),
             ("J. Varela", "South pod", 2)]

# ref, insured, peril, adjuster, stage, signed days ago, days in stage, submitted on day, claimed, collected,
# days since client contact, days since carrier email, items missing
BOOK = [
    ("CF-1041", "Harbor Lane Bakery", "Water", 1, 3, 27, 14, None, 0, 0, 19, None, ()),
    ("CF-1038", "Juniper Court HOA", "Fire", 2, 6, 92, 20, 26, 418000, 120000, 23, 4, ()),
    ("CF-1052", "The Marin Residence", "Wildfire", 3, 2, 12, 10, None, 0, 0, 3, None, ()),
    ("CF-1033", "Ridgeview Dental", "Plumbing", 4, 5, 71, 36, 34, 96000, 18000, 6, 22, ()),
    ("CF-1029", "Palm Street Apartments", "Windstorm", 1, 7, 160, 12, 28, 254000, 231000, 30, 40, ()),
    ("CF-1047", "Cole Family Home", "Theft", 2, 4, 33, 6, None, 0, 0, 2, None, ()),
    ("CF-1055", "Sunset Grill", "Fire", 3, 1, 5, 5, None, 0, 0, 1, None, ()),
    ("CF-1024", "Orchard Packing Co", "Flood", 4, 6, 118, 51, 41, 530000, 205000, 9, 18, ("Loss photos",)),
    ("CF-1044", "Vista Townhomes", "Water", 1, 5, 49, 15, 29, 142000, 40000, 5, 8, ()),
    ("CF-1050", "Nguyen Residence", "Water", 4, 3, 21, 8, None, 0, 0, 4, None, ()),
    ("CF-1031", "Summit Print Works", "Fire", 3, 7, 140, 30, 27, 188000, 176000, 50, 60, ()),
    ("CF-1036", "Lakeside Motel", "Earthquake", 2, 5, 63, 33, 30, 367000, 0, 17, 3, ()),
]

STANDARDS = [
    ("SOP-1", "Client onboarding", ("Within 3 days of signing, collect the full policy and declarations page and "
     "hold a welcome call. Tell the client who the adjuster is and what happens next.")),
    ("SOP-2", "Inspection and photos", ("Inspect the property and upload dated loss photos within 7 days of signing. "
     "Photograph every damaged room, the source of loss and any temporary repairs.")),
    ("SOP-3", "Estimate", ("The estimator delivers a line-item repair estimate within 10 days of the inspection. "
     "Order roof or aerial measurements before the estimate is written.")),
    ("SOP-4", "Submission to the carrier", ("Send the claim package with estimate and sworn proof of loss to the "
     "carrier within 30 days of signing. Log the carrier email the same day.")),
    ("SOP-5", "Client contact", ("Every open file has a logged client call or email at least every 14 days, "
     "even when there is no news.")),
    ("SOP-6", "Carrier follow-up", ("While the carrier is reviewing or negotiating, follow up in writing at least "
     "every 14 days and log it. Escalate to the attorney if the carrier misses a response date.")),
    ("SOP-7", "45-day file audit", ("At 45 days each file is audited for policy, photos, client contact, "
     "submission timing and proof of loss. Every finding ends as a system fix or a coaching item.")),
]


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, options="-c search_path=desk")


def reset(today: date | None = None) -> None:
    with connect() as c:
        c.execute(SCHEMA)
        today = today or c.execute("SELECT current_date AS d").fetchone()["d"]

        def ago(n):
            return today - timedelta(days=n)

        with c.cursor() as cur:
            cur.executemany("INSERT INTO stages VALUES (%s,%s,%s,%s,%s,%s)", STAGES)
            cur.executemany("INSERT INTO adjusters (name, pod, tier) VALUES (%s,%s,%s)", ADJUSTERS)
            cur.executemany("INSERT INTO standards VALUES (%s,%s,%s)", STANDARDS)
        for (ref, insured, peril, adj, stage, age, in_stage, sub, claimed, collected, client, carrier, missing) in BOOK:
            signed = ago(age)
            sent = None if sub is None else signed + timedelta(days=sub)
            cid = c.execute(
                "INSERT INTO claims (ref, insured, peril, adjuster_id, stage, signed, stage_since, submitted, claimed,"
                " collected) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                (ref, insured, peril, adj, stage, signed, ago(in_stage), sent, claimed, collected)).fetchone()["id"]
            for position, *_, item, _trigger in STAGES:
                if position < stage and item not in missing:
                    c.execute("INSERT INTO file_items VALUES (%s,%s,%s)", (cid, item, ago(in_stage)))
            log = [(cid, "client call", ago(client), "Status update with the client")]
            if carrier is not None:
                log.append((cid, "carrier email", ago(carrier), "Followed up with the desk adjuster"))
            for row in log:
                c.execute("INSERT INTO activity (claim_id, kind, at, note) VALUES (%s,%s,%s,%s)", row)
