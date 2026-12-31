"""What the page, the board summary and the evidence pack are built from: one visitor's own database."""

import csv
import hashlib
import html
import io
import json
import math
import sqlite3
import zipfile
from datetime import date, timedelta
from statistics import median

from .controls import CONTROLS, population, sample
from .data import END, START, TODAY

TARGETS = {"security review": 3, "exception request": 5}


def exceptions(db, cid):
    out = []
    for r in db.execute("select * from exceptions where control=? order by start, key", (cid,)):
        e = dict(r)
        e["rows"] = json.loads(e["rows"])
        e["days"] = (date.fromisoformat(e["end_day"] or TODAY.isoformat()) - date.fromisoformat(e["start"])).days + 1
        dec = db.execute("select kind, owner, note, until, made_on from decisions where control=? and key=? order by id desc", (cid, e["key"])).fetchone()
        e["decision"] = dict(dec) if dec else None
        e["fix_recorded"] = bool(db.execute("select 1 from fixes where control=? and key=?", (cid, e["key"])).fetchone())
        del e["control"], e["first_seen"]
        out.append(e)
    return out


def strip(found):
    days = ["0"] * ((END - START).days + 1)
    for e in found:
        a = (date.fromisoformat(e["start"]) - START).days
        b = (date.fromisoformat(e["end_day"]) if e["end_day"] else TODAY) - START
        for i in range(a, min(b.days + 1, len(days))):
            days[i] = "1"
    return "".join(days)


def controls(db):
    out = []
    for cid, name, soc2, iso, _, _, _, rule, risk, fix_label in CONTROLS:
        found = exceptions(db, cid)
        days = strip(found)
        runs = [dict(r) for r in db.execute("select open_now, total from runs where control=? order by n", (cid,))]
        out.append({"id": cid, "name": name, "soc2": soc2, "iso": iso, "rule": rule, "risk": risk, "fix_label": fix_label,
                    "population": len(population(db, cid)), "exceptions": found, "days": days, "failed_days": days.count("1"),
                    "open_now": runs[-1]["open_now"], "runs": len(runs)})
    return out


def friction(db):
    out = []
    for kind, target in TARGETS.items():
        rows = [dict(r) for r in db.execute("select * from requests where kind=? order by opened", (kind,))]
        for r in rows:
            r["days"] = (date.fromisoformat(r["answered"] or TODAY.isoformat()) - date.fromisoformat(r["opened"])).days
        done = [r for r in rows if r["answered"]]
        waits = sorted(r["days"] for r in done)
        months = []
        for m in sorted({r["opened"][:7] for r in rows}):
            mine = [r["days"] for r in done if r["opened"][:7] == m]
            months.append({"month": m, "answered": len(mine), "median": median(mine) if mine else None})
        out.append({"kind": kind, "target": target, "asked": len(rows), "answered": len(done), "median": median(waits),
                    "p90": waits[math.ceil(0.9 * len(waits)) - 1], "over_target": sum(w > target for w in waits),
                    "open": [r for r in rows if not r["answered"]], "slowest": sorted(done, key=lambda r: -r["days"])[:5], "months": months})
    return out


def state(db):
    cs = controls(db)
    found = [e for c in cs for e in c["exceptions"]]
    return {"period": {"start": START.isoformat(), "end": END.isoformat(), "today": TODAY.isoformat()}, "controls": cs, "friction": friction(db),
            "summary": {"controls": len(cs), "clean": sum(not c["exceptions"] for c in cs), "with_exceptions": sum(bool(c["exceptions"]) for c in cs),
                        "failing_today": sum(c["open_now"] > 0 for c in cs), "exceptions": len(found),
                        "open": sum(e["end_day"] is None for e in found), "undecided": sum(e["decision"] is None for e in found)}}


def nice(s):
    return date.fromisoformat(s).strftime("%b %-d, %Y")


def decided(e):
    d = e["decision"]
    if not d:
        return "No decision yet"
    if d["kind"] == "accept":
        return f"Risk accepted until {nice(d['until'])}: {d['note']}"
    return f"{d['owner']} by {nice(d['until'])}" + (f": {d['note']}" if d["note"] else "")


def board(db):
    s = state(db)
    sm, esc = s["summary"], html.escape
    bad = sorted((c for c in s["controls"] if c["exceptions"]), key=lambda c: (-c["open_now"], -c["failed_days"]))
    rows = "".join(
        f"<tr><td><b>{esc(c['name'])}</b><br>{esc(c['risk'])}</td><td>{c['failed_days']} days, {len(c['exceptions'])} case(s)</td>"
        f"<td>{'Still happening: ' + str(c['open_now']) if c['open_now'] else 'Stopped'}</td>"
        f"<td>{'<br>'.join(esc(decided(e)) for e in c['exceptions'])}</td></tr>" for c in bad)
    waits = "".join(f"<li>{esc(f['kind'].capitalize())}s: half were answered within {f['median']:g} days, nine in ten within {f['p90']} days "
                    f"(our target: {f['target']}). {len(f['open'])} are waiting now.</li>" for f in s["friction"])
    soon = (TODAY + timedelta(days=30)).isoformat()
    asks = []
    if sm["undecided"]:
        asks.append(f"{sm['undecided']} exception(s) have no owner and no accepted risk. Each needs one of the two.")
    for c in bad:
        for e in c["exceptions"]:
            d = e["decision"]
            if d and d["kind"] == "accept":
                asks.append(f"Accepted risk to confirm, {c['name']}: {e['subject']} until {nice(d['until'])}."
                            + (" It ends within 30 days." if d["until"] <= soon else ""))
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Security: one page for the board (made-up data)</title>
<style>body{{font:15px/1.45 system-ui,sans-serif;max-width:880px;margin:24px auto;padding:0 14px;color:#16202b}}
table{{border-collapse:collapse;width:100%}}td,th{{border-top:1px solid #cfd8e3;padding:7px 8px;text-align:left;vertical-align:top}}
@media(max-width:600px){{tr{{display:block;border-top:2px solid #cfd8e3}}td{{display:block;border:0}}th{{display:none}}}}</style>
<h1>Security: where we stand</h1>
<p>Sample company, made-up data. {nice(s['period']['start'])} to {nice(s['period']['end'])}.</p>
<p><b>{sm['clean']} of {sm['controls']} safeguards held every day.</b> {sm['with_exceptions']} did not; {sm['failing_today']} of those are still failing today.
An outside examiner looks at the whole period, so a repair today stops the harm but the gap stays on the record.</p>
<h2>What could go wrong, and who has it</h2>
<table><tr><th>Safeguard and risk</th><th>How long</th><th>Today</th><th>Owner and date, or accepted risk</th></tr>{rows}</table>
<h2>Cost to engineering</h2><ul>{waits}</ul>
<h2>Needed from leadership</h2><ul>{''.join(f'<li>{esc(a)}</li>' for a in asks) or '<li>Nothing today.</li>'}</ul></html>"""


def cell(v):
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def table_csv(rows):
    if not rows:
        return "none\n"
    keys = list(dict.fromkeys(k for r in rows for k in r))
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(keys)
    w.writerows([cell(r.get(k)) for k in keys] for r in rows)
    return out.getvalue()


def pack(db: sqlite3.Connection) -> bytes:
    files = {}
    lines = ["# Evidence pack (made-up data)", "", f"Period tested: {START} to {END}. Tests run over every row of each population.",
             "The sample is 10 rows (or all) picked by a hash, so it is the same every time for the same data.", "",
             "| Control | SOC 2 | ISO 27001:2022 | Population | Sample | Exceptions | Failing today | Result |", "|---|---|---|---|---|---|---|---|"]
    for c in controls(db):
        pop = population(db, c["id"])
        picked = sample(c["id"], pop)
        found = c["exceptions"]
        result = "Exceptions noted" if found else "No exceptions noted"
        lines.append(f"| {c['id']} {c['name']} | {c['soc2']} | {c['iso']} | {len(pop)} | {len(picked)} | {len(found)} | {c['open_now']} | {result} |")
        files[f"{c['id']}/population.csv"] = table_csv(pop)
        files[f"{c['id']}/sample.csv"] = table_csv(picked)
        files[f"{c['id']}/exceptions.csv"] = table_csv([
            {"item": e["subject"], "finding": e["detail"], "first_day": e["start"], "last_day": e["end_day"] or "still failing",
             "days": e["days"], "decision": decided(e)} for e in found])
        files[f"{c['id']}/rows.json"] = json.dumps({e["subject"]: e["rows"] for e in found}, indent=1)
    files["summary.md"] = "\n".join(lines) + "\n"
    files["manifest.json"] = json.dumps({n: hashlib.sha256(t.encode()).hexdigest() for n, t in sorted(files.items())}, indent=1)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in sorted(files.items()):
            z.writestr(name, text)
    return buf.getvalue()
