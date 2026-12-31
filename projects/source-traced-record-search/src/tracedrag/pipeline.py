"""Feeds to checked records, records to chunks with lineage, chunks to ranked sources. SQLite holds it all."""
import hashlib
import json
import math
import re
import sqlite3
import xml.etree.ElementTree as ET
from collections import Counter

from tracedrag import data

CHECKS = {
    "duplicate": "Same message sent twice",
    "patient": "Patient is not in the master list",
    "date": "Date is missing or in the future",
    "unit": "Lab value has no unit",
    "total": "Claim total differs from its lines",
}
CHUNKING = {"section": "One chunk per section", "record": "One chunk per whole record", "fixed": "Every 8 words"}
STOP = {
    "the", "a", "an", "of", "on", "in", "is", "was", "were", "what", "when", "why", "how", "did", "does", "do", "any",
    "for", "to", "and", "with", "has", "have", "be", "it", "its", "after", "many", "patient", "s",
}
FLOOR = 0.18


def _date(s):
    return s.replace("-", "")[:8]


def parse_hl7(raw):
    seg = {}
    for line in re.split(r"[\r\n]+", raw.strip()):
        f = line.split("|")
        seg.setdefault(f[0], f)
    try:
        msh, pid, obx = seg["MSH"], seg["PID"], seg["OBX"]
        ctl, mrn = msh[9], pid[3].split("^")[0]
        date = _date(seg["OBR"][7]) if "OBR" in seg else ""
        name, value, unit = obx[3].split("^")[-1], obx[5], obx[6]
        flag = {"H": " (above range)", "L": " (below range)"}.get(obx[8] if len(obx) > 8 else "", "")
    except (KeyError, IndexError):
        raise ValueError("not a readable HL7 v2 result: MSH, PID and OBX segments are needed") from None
    text = f"{name} lab result value: {value} {unit}".rstrip() + f"{flag}, collected {date}."
    return {"id": ctl, "system": "HL7 v2 lab feed", "kind": "lab", "patient": mrn, "date": date,
            "sections": [("Result", text)], "unit_missing": not unit, "raw": raw}


def parse_fhir(r):
    start = _date(r.get("period", {}).get("start", ""))
    text = f"{r['type'][0]['text']} on {start or 'no date'}. Reason: {r['reasonCode'][0]['text']}."
    return {"id": r["id"], "system": "FHIR R4 scheduling", "kind": "visit",
            "patient": r["subject"]["reference"].split("/")[-1], "date": start,
            "sections": [("Encounter", text)], "raw": json.dumps(r)}


def parse_ccda(raw):
    doc = ET.fromstring(raw)  # only the built-in documents reach this parser
    sections = [(s.get("title"), s.text.strip()) for s in doc.iter("section")]
    return {"id": doc.get("id"), "system": "Clinical notes (C-CDA style)", "kind": "note",
            "patient": doc.get("patient"), "date": doc.get("date"), "sections": sections, "raw": raw}


def parse_x12(raw):
    segs = [s.split("*") for s in raw.split("~") if s]
    one = {s[0]: s for s in segs}
    lines = [(s[1].split(":")[1], float(s[2])) for s in segs if s[0] == "SV1"]
    cid, total, date = one["CLM"][1], float(one["CLM"][2]), one["DTP"][3]
    dx = one["HI"][1].split(":")[1]
    text = (f"Claim {cid} billed {total:.0f} dollars for service date {date}: procedure codes "
            f"{', '.join(c for c, _ in lines)}. Diagnosis code {dx}.")
    return {"id": cid, "system": "X12 837 claims", "kind": "claim", "patient": one["NM1"][-1], "date": date,
            "sections": [("Claim", text)], "bad_total": abs(total - sum(a for _, a in lines)) > 0.005, "raw": raw}


def parse_campaign(c):
    text = (f"Campaign {c['name']}: sent {c['sent']}, opened {c['opened']}, "
            f"booked {c['booked']} appointments, {c['date']}.")
    return {"id": c["id"], "system": "Marketing export", "kind": "campaign", "patient": "", "date": c["date"],
            "sections": [("Campaign", text)], "raw": json.dumps(c)}


def records(extra=()):
    out = [parse_hl7(m) for m in data.HL7] + [parse_fhir(r) for r in data.FHIR]
    out += [parse_ccda(d) for d in data.CCDA] + [parse_x12(c) for c in data.X12]
    out += [parse_campaign(c) for c in data.CAMPAIGN]
    return out + [parse_hl7(m) for m in extra]


def problems(rec, seen, on):
    found = []
    if "duplicate" in on and (rec["system"], rec["id"]) in seen:
        found.append("duplicate")
    if "patient" in on and rec["kind"] != "campaign" and rec["patient"] not in data.PATIENTS:
        found.append("patient")
    if "date" in on and not (len(rec["date"]) == 8 and rec["date"] <= data.TODAY):
        found.append("date")
    if "unit" in on and rec.get("unit_missing"):
        found.append("unit")
    if "total" in on and rec.get("bad_total"):
        found.append("total")
    return found


def chunks(rec, how):
    who = f"{rec['patient']} " if rec["patient"] else ""
    if how == "section":
        return [(t, f"{who}{t}: {x}") for t, x in rec["sections"]]
    whole = " ".join(f"{t}: {x}" for t, x in rec["sections"])
    if how == "record":
        return [("Whole record", who + whole)]
    w = whole.split()
    return [(f"Words {i + 1}-{min(i + 8, len(w))}", who + " ".join(w[i:i + 8])) for i in range(0, len(w), 8)]


def tokens(s):
    return [t.rstrip("s") if len(t) > 3 else t for t in re.findall(r"[a-z0-9]+", s.lower()) if t not in STOP]


def vector(s, dims=256):
    v = [0.0] * dims
    for t in tokens(s):
        p = f"  {t} "
        for i in range(len(p) - 2):
            v[int(hashlib.md5(p[i:i + 3].encode()).hexdigest(), 16) % dims] += 1
    n = math.sqrt(sum(x * x for x in v)) or 1
    return [x / n for x in v]


def build(how="section", checks=None, extra=()):
    on = set(CHECKS if checks is None else checks)
    db = sqlite3.connect(":memory:")
    db.executescript(
        "create table record(rid integer primary key, id text, system text, kind text, patient text, date text,"
        " raw text, held text);"
        "create table chunk(cid integer primary key, rid int references record, part text, body text, vec text);"
    )
    seen, digest = set(), hashlib.sha256(f"{how}|{sorted(on)}".encode())
    for rec in records(extra):
        held = problems(rec, seen, on)
        seen.add((rec["system"], rec["id"]))
        rid = db.execute("insert into record(id,system,kind,patient,date,raw,held) values(?,?,?,?,?,?,?)",
                         (rec["id"], rec["system"], rec["kind"], rec["patient"], rec["date"], rec["raw"],
                          "; ".join(CHECKS[h] for h in held))).lastrowid
        if held:
            continue
        for part, body in chunks(rec, how):
            db.execute("insert into chunk(rid,part,body,vec) values(?,?,?,?)",
                       (rid, part, body, json.dumps(vector(body))))
            digest.update(body.encode())
    return db, "ds-" + digest.hexdigest()[:10]


def pipeline_health(db):
    q = ("select system, count(*), sum(held=''), sum(held!=''), max(case when held='' then date end)"
         " from record group by system order by min(rid)")
    return [dict(zip(("system", "received", "loaded", "held", "newest"), r, strict=True)) for r in db.execute(q)]


def search(db, question, role, patient="", access=True, k=3):
    where, args = "r.held=''", []
    if access:
        kinds = data.ROLES[role]
        where += f" and r.kind in ({','.join('?' * len(kinds))})"
        args += kinds
    if patient:
        where += " and (r.patient=? or r.kind='campaign')"
        args.append(patient)
    rows = db.execute("select c.cid, c.part, c.body, c.vec, r.id, r.system, r.kind, r.date, r.patient from chunk c"
                      f" join record r using(rid) where {where}", args).fetchall()
    if not rows:
        return []
    docs = [tokens(r[2]) for r in rows]
    avg = sum(map(len, docs)) / len(docs)
    df = Counter(t for d in docs for t in set(d))
    q = set(tokens(question))
    qv = vector(question)
    latest = bool(re.search(r"\b(latest|newest|last|most recent|current)\b", question.lower()))
    scored = []
    for r, d in zip(rows, docs, strict=True):
        tf = Counter(d)
        bm = sum(math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5)) * tf[t] * 2.2
                 / (tf[t] + 1.2 * (0.25 + 0.75 * len(d) / avg)) for t in q if t in tf)
        cover = len(q & set(d)) / len(q) if q else 0
        cos = sum(a * b for a, b in zip(qv, json.loads(r[3]), strict=True))
        score = 0.5 * cover + 0.3 * cos + 0.2 * min(bm / 6, 1)
        if cover and score >= FLOOR:
            scored.append((round(score, 3), r))
    scored.sort(key=lambda s: (-s[0], -int(s[1][7] or 0), s[1][0]))
    if latest and scored:
        top = [s for s in scored if s[0] >= scored[0][0] - 0.12]
        top.sort(key=lambda s: (-int(s[1][7] or 0), -s[0]))
        scored = top + scored[len(top):]
    return [{"score": s, "chunk": r[0], "part": r[1], "text": r[2], "record": r[4], "system": r[5], "kind": r[6],
             "date": r[7], "patient": r[8]} for s, r in scored[:k]]


def answer(db, version, question, role, patient="", access=True):
    hits = search(db, question, role, patient, access)
    for h in hits:
        sql = "select raw from record where id=? and held='' order by rid limit 1"
        h["source"] = db.execute(sql, (h["record"],)).fetchone()[0]
        h["lineage"] = f"{h['system']} → record {h['record']} → {h['part']} → chunk {h['chunk']} → dataset {version}"
    return {"answer": hits[0]["text"] if hits else None, "sources": hits, "dataset": version}


def evaluate(how="section", checks=None, access=True):
    db, version = build(how, checks)
    held_ids = {r[0] for r in build(how, None)[0].execute("select id from record where held!='' and id not in"
                                                          " (select id from record where held='')")}
    rows = []
    for question, role, patient, want, words in data.QUESTIONS:
        hits = search(db, question, role, patient, access)
        got = [h["record"] for h in hits]
        leak = [h["record"] for h in hits if h["kind"] not in data.ROLES[role]]
        bad = [g for g in got if g in held_ids]
        ok = (not got) if want is None else (got[:1] == [want])
        rows.append({"question": question, "role": role, "patient": patient, "expected": want, "got": got,
                     "first": ok, "top3": ok if want is None else want in got, "leak": leak, "bad": bad,
                     "complete": ok and (want is None or words in hits[0]["text"])})
    n = len(rows)
    first, top3 = sum(r["first"] for r in rows), sum(r["top3"] for r in rows)
    complete = sum(r["complete"] for r in rows)
    leaks, bad = sum(bool(r["leak"]) for r in rows), sum(bool(r["bad"]) for r in rows)
    reasons = []
    if top3 < 0.9 * n:
        reasons.append(f"right source in the top three for only {top3} of {n}")
    if complete < 0.9 * n:
        reasons.append(f"complete answer for only {complete} of {n}")
    if leaks:
        reasons.append(f"{leaks} questions showed a record the role may not see")
    if bad:
        reasons.append(f"{bad} questions drew on a record that should have been held")
    return {"total": n, "first": first, "top3": top3, "complete": complete, "leaks": leaks, "bad": bad,
            "dataset": version, "release": "BLOCKED" if reasons else "PASS", "reasons": reasons, "rows": rows}


def export(how="section", checks=None):
    db, version = build(how, checks)
    q = "select c.cid, c.body, r.id, r.system, r.kind, r.date from chunk c join record r using(rid) order by c.cid"
    return "".join(json.dumps({"dataset": version, "chunk": c, "text": b, "record": i, "system": s, "kind": k,
                               "date": d}) + "\n" for c, b, i, s, k, d in db.execute(q))
