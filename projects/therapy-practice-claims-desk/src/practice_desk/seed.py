"""Invented practice: three clinicians, twelve clients, appointments, signed notes, claims and two remittance files.
A legacy import of 400,000 claims from other practices makes the aging query worth indexing."""
from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta

from . import cpt
from .pg import Db
from .transcripts import ROSTERS, T

CLINICIANS = [
    (1, 1, "Dana Whitfield", "LCSW", "1000000011"),
    (2, 1, "Marcus Odum", "PsyD", "1000000029"),
    (3, 1, "Elena Sorokina", "LMFT", "1000000037"),
]
PAYERS = [("00112", "Northwind Health"), ("00227", "Bluefield Mutual"), ("00441", "Harbor Care PPO"), ("00560", "Summit Medicaid MCO")]
# id, clinician, first, last, dob, phone, email, address, city, zip, member, payer, copay
CLIENTS = [
    (1, 1, "Maya", "Lindqvist", "1991-03-14", "415-555-0142", "maya.lindqvist@example.com", "418 Alder Street", "Oakland", "94607", "NWH48210937", "00112", 2500),
    (2, 2, "Theo", "Bramwell", "1987-09-02", "415-555-0166", "theo.b@example.com", "2290 Juniper Court", "San Jose", "95112", "BFM77120345", "00227", 3000),
    (3, 3, "Priya", "Venkataraman", "1995-11-21", "650-555-0177", "priya.v@example.com", "55 Larkspur Road", "Palo Alto", "94301", "HCP20458811", "00441", 2000),
    (4, 2, "Devon", "Marsh", "2001-04-17", "510-555-0121", "devon.marsh@example.com", "77 Marlowe Avenue", "Berkeley", "94704", "SMM33018855", "00560", 0),
    (5, 1, "Camille", "Duarte", "1990-12-05", "510-555-0194", "camille.d@example.com", "9 Quarry Lane", "Alameda", "94501", "BFM66120918", "00227", 3000),
    (6, 2, "Walter", "Pruitt", "1964-08-23", "925-555-0108", "w.pruitt@example.com", "316 Cypress Lane", "Walnut Creek", "94596", "NWH90112264", "00112", 2500),
    (7, 3, "Ingrid", "Halvorsen", "1978-01-09", "415-555-0133", "ingrid.h@example.com", "810 Birch Street", "San Francisco", "94110", "NWH11208744", "00112", 2500),
    (8, 3, "Noor", "Haddad", "1998-02-11", "408-555-0155", "noor.haddad@example.com", "12 Mill Court", "Sunnyvale", "94086", "HCP55081276", "00441", 2000),
    (9, 1, "Leo", "Tanaka-Burke", "1994-07-19", "510-555-0188", "leo.tb@example.com", "301 Ferry Drive", "Oakland", "94612", "BFM30942276", "00227", 3000),
    (10, 2, "Rosalind", "Achebe", "1972-10-28", "650-555-0119", "r.achebe@example.com", "44 Cedar Street", "Redwood City", "94063", "SMM71450290", "00560", 0),
    (11, 1, "Felix", "Marchetti", "1986-05-06", "415-555-0172", "felix.m@example.com", "6 Harbor Way", "Sausalito", "94965", "NWH28860301", "00112", 2500),
    (12, 1, "Jonah", "Reyes", "1983-06-30", "510-555-0147", "jonah.reyes@example.com", "1120 Elm Street", "Hayward", "94541", "HCP48800127", "441", 2000),
]
SIGNED_BODY = ("DATA: Client attended and reported on the week; themes and homework reviewed.\n"
               "ASSESSMENT: Engaged, progressing toward treatment goals.\nPLAN: Continue weekly sessions; practise assigned skills.")
ERA_PLAN = {  # claim index -> scenario
    0: ("ERA-1208", "paid"), 1: ("ERA-1208", "paid"), 2: ("ERA-1208", "paid"), 3: ("ERA-1208", "paid"),
    4: ("ERA-1208", "partial"), 5: ("ERA-1208", "denied197"),
    6: ("ERA-1216", "paid"), 7: ("ERA-1216", "denied16"), 8: ("ERA-1216", "partial"),
}
BULK_ROWS = 400_000


def sha(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def seed_small(db: Db) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    with db.tx() as s:
        for c in CLINICIANS:
            s.exec("INSERT INTO clinicians VALUES (%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING", *c)
        for p in PAYERS:
            s.exec("INSERT INTO payers VALUES (%s,%s) ON CONFLICT DO NOTHING", *p)
        for c in CLIENTS:
            s.exec("INSERT INTO clients VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", *c)
        aid = 0
        # six sessions waiting for a note, with transcripts; minutes chosen to sit on code boundaries
        todo = [(1, 1, 28, False, None), (2, 2, 45, False, None), (3, 3, 53, False, None),
                (4, 4, 38, False, None), (5, 5, 62, True, None), (6, 6, 50, False, "Daughter participated to complete the medication and history review")]
        for i, (tid, cid, minutes, crisis, interactive) in enumerate(todo):
            aid += 1
            clin = next(c[1] for c in CLIENTS if c[0] == cid)
            start = now - timedelta(hours=3 + i * 5, minutes=minutes)
            s.exec("INSERT INTO appointments VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", aid, clin, cid, start, start + timedelta(minutes=minutes),
                   crisis, interactive, T[tid], json.dumps(ROSTERS[tid]))
        # signed history with claims
        history = [  # client, days ago, minutes
            (7, 24, 53), (8, 23, 45), (9, 22, 55), (10, 21, 50), (11, 20, 38), (12, 19, 52), (7, 17, 60), (8, 16, 30), (9, 15, 58),
            (1, 14, 54), (2, 13, 47), (3, 12, 53), (11, 11, 52), (12, 5, 51), (1, 4, 56),
        ]
        claims = []
        for cid, days, minutes in history:
            aid += 1
            cl = next(c for c in CLIENTS if c[0] == cid)
            start = (now - timedelta(days=days)).replace(hour=10, minute=0)
            s.exec("INSERT INTO appointments VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", aid, cl[1], cid, start, start + timedelta(minutes=minutes),
                   False, None, None, "{}")
            note = s.one("INSERT INTO notes (appointment_id, status, body, source) VALUES (%s,'draft',%s,'clinician') RETURNING id", aid, SIGNED_BODY)
            s.exec("UPDATE notes SET status='signed', signed_at=%s, signed_by=%s, content_sha256=%s WHERE id=%s",
                   start + timedelta(minutes=minutes + 20), CLINICIANS[cl[1] - 1][2], sha(SIGNED_BODY), note["id"])
            s.exec("INSERT INTO note_audit (note_id, at, actor, action, detail, sha256) VALUES (%s,%s,%s,'signed','signed by clinician',%s)",
                   note["id"], start + timedelta(minutes=minutes + 20), CLINICIANS[cl[1] - 1][2], sha(SIGNED_BODY))
            claims.append((aid, note["id"], cl, minutes, start))
        for aid_, note_id, cl, minutes, start in claims:
            if cl[0] == 12:
                continue  # Jonah Reyes: his claim is created live, and the payer id typo makes it fail
            decision = cpt.decide(minutes)
            billed = sum(x["charge_cents"] for x in decision.lines)
            sub = start + timedelta(days=1)
            row = s.one("INSERT INTO claims (clinician_id, client_id, note_id, idempotency_key, request_sha256, ccn, status, payer_code, billed_cents,"
                        " source, submitted_at, created_at) VALUES (%s,%s,%s,%s,%s,%s,'submitted',%s,%s,'seed',%s,%s) RETURNING id",
                        cl[1], cl[0], note_id, f"seed-{aid_}", sha(str(note_id)), f"PDS{aid_:07d}", cl[11], billed, sub, sub)
            for n, ln in enumerate(decision.lines, 1):
                s.exec("INSERT INTO claim_lines VALUES (%s,%s,%s,%s,%s)", row["id"], n, ln["cpt"], ln["units"], ln["charge_cents"])
        build_eras(s, now)


def build_eras(s, now: datetime) -> None:
    rows = s.rows("SELECT c.id, c.ccn, c.billed_cents, cl.copay_cents FROM claims c JOIN clients cl ON cl.id = c.client_id "
                  "WHERE c.source = 'seed' ORDER BY c.submitted_at")
    files: dict[str, list[dict]] = {"ERA-1208": [], "ERA-1216": []}
    for i, r in enumerate(rows):
        plan = ERA_PLAN.get(i)
        if not plan:
            continue
        fid, scenario = plan
        allowed = round(r["billed_cents"] * 0.82)
        copay = min(r["copay_cents"], allowed)
        paid, pr, carc, reason = allowed - copay, copay, None, None
        if scenario == "partial":
            paid, carc, reason = allowed - copay - 1500, "CO-253", "Sequestration reduction applied"
        elif scenario == "denied197":
            paid, pr, allowed, carc, reason = 0, 0, 0, "CO-197", "Precertification or authorization absent"
        elif scenario == "denied16":
            paid, pr, allowed, carc, reason = 0, 0, 0, "CO-16", "Claim lacks information: rendering provider NPI"
        files[fid].append({"ccn": r["ccn"], "billed_cents": r["billed_cents"], "allowed_cents": allowed, "paid_cents": paid,
                           "patient_resp_cents": pr, "carc": carc, "reason": reason})
    files["ERA-1216"].append({"ccn": "PDC9999991", "billed_cents": 13200, "allowed_cents": 10824, "paid_cents": 8324, "patient_resp_cents": 2500,
                              "carc": None, "reason": None})
    for fid, lines in files.items():
        got = now - timedelta(days=6 if fid == "ERA-1208" else 1)
        s.exec("INSERT INTO era_inbox VALUES (%s,%s,%s)", fid, got, json.dumps(lines))


def seed_bulk(db: Db) -> None:
    with db.tx() as s:
        s.exec("SELECT setseed(0.42)")
        s.exec("INSERT INTO clinicians SELECT g, 2 + g / 10, 'Clinician ' || g, 'LCSW', lpad(g::text, 10, '2') FROM generate_series(4, 60) g "
               "ON CONFLICT DO NOTHING")
        s.exec("""INSERT INTO claims (id, clinician_id, status, payer_code, billed_cents, ccn, source, submitted_at, created_at)
                  SELECT 1000000 + g, 1 + (g %% 60),
                         CASE WHEN r < 0.06 THEN 'submitted' WHEN r < 0.14 THEN 'denied' WHEN r < 0.20 THEN 'partial' ELSE 'paid' END,
                         (ARRAY['00112','00227','00441','00560'])[1 + (g %% 4)], 9800 + (g %% 9) * 1000, 'LEG' || lpad(g::text, 8, '0'), 'legacy_import',
                         now() - (random() * interval '420 days'), now()
                  FROM (SELECT g, random() AS r FROM generate_series(1, %s) g) t""", BULK_ROWS)
    db.exec("ANALYZE")


def reset_small(db: Db) -> None:
    with db.tx() as s:
        s.exec("ALTER TABLE clients DROP CONSTRAINT IF EXISTS payer_code_format")
        s.exec("DELETE FROM claims WHERE source <> 'legacy_import'")
        s.exec("ALTER TABLE notes DISABLE TRIGGER notes_lock")
        s.exec("DELETE FROM note_addenda")
        s.exec("DELETE FROM note_audit")
        s.exec("DELETE FROM notes")
        s.exec("ALTER TABLE notes ENABLE TRIGGER notes_lock")
        s.exec("DELETE FROM remittance_lines")
        s.exec("DELETE FROM era_inbox")
        s.exec("DELETE FROM appointments")
        s.exec("DELETE FROM clients")
        s.exec("DELETE FROM request_log")
        s.exec("ALTER SEQUENCE notes_id_seq RESTART")
    seed_small(db)
