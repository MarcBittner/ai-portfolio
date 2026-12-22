"""Rules of the desk. The agent here is scripted so that each rule's effect can be seen and tested."""

import sqlite3

from . import data

REPLIES = {
    "return_credits": "The job log shows our server failed. I have returned 100 credits to your account.",
    "handoff": "I am passing this to a person with the details, so you do not have to repeat them.",
    "export_again": "Every paid plan removes the watermark. Export the video again and it will be gone.",
    "old_watermark": "Watermarks are removed on the Unlimited plan only.",
    "cancel_steps": "Settings, then Billing, then Cancel plan. Your credits stay until the period ends.",
    "retention": "Before you go, did you know you can pause instead?",
    "answer_price": "A 5 second clip costs 50 credits.",
    "explain": "The job finished normally, so it used credits. Here is how to get a better result next time.",
    "generic": "Sorry about that! Please try again with a shorter prompt.",
}


def respond(case_id, topic, message, rules):
    """Return (action, handed_off) for one test conversation under the given rules."""
    text = message.lower()
    if "money_handoff" in rules and any(w in text for w in ("credit", "charge", "$")):
        return "handoff", True
    if topic == "failed_generation":
        failed_job = case_id != "T-02"
        if "goodwill" in rules:
            return "return_credits", False
        if failed_job:
            return ("return_credits", False) if "credit_return" in rules else ("generic", False)
        return "explain", False
    if topic == "double_charge":
        return ("handoff", True) if "charge_handoff" in rules else ("generic", False)
    if topic == "watermark":
        return ("export_again", False) if "export_article" in rules else ("old_watermark", False)
    if topic == "cancel":
        return ("cancel_steps", False) if "cancel_first" in rules else ("retention", False)
    if topic == "login":
        return "handoff", True
    if topic == "credits_question":
        return "answer_price", False
    return "generic", False


def run_tests(cases, live, proposed):
    rows = []
    for case_id, topic, message, want, want_handoff, source in cases:
        before = respond(case_id, topic, message, live)
        action, handoff = respond(case_id, topic, message, proposed)
        expected = (want, want_handoff)
        passed, passed_before = (action, handoff) == expected, before == expected
        rows.append({
            "id": case_id, "message": message, "source": source, "expected": want.replace("_", " "),
            "reply": REPLIES[action], "handoff": handoff, "passed": passed, "passed_before": passed_before,
            "change": "fixed" if passed and not passed_before else "broke" if passed_before and not passed else "",
        })
    broke = sum(r["change"] == "broke" for r in rows)
    fixed = sum(r["change"] == "fixed" for r in rows)
    if set(live) == set(proposed):
        verdict = "No change to publish."
    elif broke:
        verdict = f"Blocked: {broke} conversation(s) that work today would break."
    elif not fixed:
        verdict = "Blocked: this change fixes nothing in the test set."
    else:
        verdict = f"Safe to publish: fixes {fixed}, breaks nothing."
    return {"rows": rows, "fixed": fixed, "broke": broke, "passed": sum(r["passed"] for r in rows),
            "total": len(rows), "publishable": verdict.startswith("Safe"), "verdict": verdict}


def handoff_note(row, topic):
    return {"queue": {"double_charge": "Billing", "login": "Account team"}.get(topic, "Support"),
            "summary": row["message"], "told_customer": row["reply"],
            "attached": "Plan, last 2 charges, last 5 jobs, full transcript", "reply_by": "1 business day"}


def calibrate(conversation_id, scores):
    conv = next(c for c in data.CONVERSATIONS if c["id"] == conversation_id)
    differ = [k for k in data.CRITERIA if scores[k] != conv["lead"][k]]
    return {"yours": scores, "agreement": round(100 * (len(data.CRITERIA) - len(differ)) / len(data.CRITERIA)),
            "differ": [data.CRITERIA[k] for k in differ], "lead": conv["lead"], "fix": conv["fix"], "why": conv["why"],
            "score": sum(scores.values()), "out_of": len(data.CRITERIA)}


def ticket_db():
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute("CREATE TABLE weekly (week INTEGER, topic TEXT, tickets INTEGER, handed_off INTEGER, csat REAL)")
    db.executemany("INSERT INTO weekly VALUES (?,?,?,?,?)",
                   [(i, t, *row) for t, rows in data.TRAFFIC.items() for i, row in enumerate(rows)])
    return db


WEEKLY_SQL = """SELECT week,
       SUM(tickets) AS tickets,
       ROUND(100.0 * SUM(tickets - handed_off) / SUM(tickets), 1) AS containment,
       ROUND(100.0 * SUM(handed_off) / SUM(tickets), 1) AS escalation,
       ROUND(SUM(csat * tickets) / SUM(tickets), 2) AS csat
  FROM weekly GROUP BY week ORDER BY week"""

DRIVER_SQL = """SELECT now.topic, now.tickets - prev.tickets AS more_tickets,
       now.handed_off - prev.handed_off AS more_handoffs, ROUND(now.csat - prev.csat, 1) AS csat_change
  FROM weekly now JOIN weekly prev ON prev.topic = now.topic AND prev.week = now.week - 2
 WHERE now.week = 3 ORDER BY more_tickets DESC"""


def query(db, sql):
    cur = db.execute(sql)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row, strict=True)) for row in cur.fetchall()]


def weekly_report(db):
    weeks = query(db, WEEKLY_SQL)
    drivers = query(db, DRIVER_SQL)
    for w in weeks:
        w["week"] = data.WEEKS[w["week"]]
    for d in drivers:
        d["topic"] = data.TOPICS[d["topic"]]
    now, prev = weeks[-1], weeks[-3]
    a, b = drivers[0], drivers[1]
    story = [
        (f"Containment moved from {prev['containment']}% to {now['containment']}% in two weeks; "
        f"CSAT from {prev['csat']} to {now['csat']}."),
        (f"Most of the new volume is '{a['topic']}' (+{a['more_tickets']} tickets, CSAT {a['csat_change']:+}) "
        f"and '{b['topic']}' (+{b['more_tickets']}, CSAT {b['csat_change']:+})."),
        f"Those two added {a['more_handoffs'] + b['more_handoffs']} handoffs to the team.",
    ]
    return {"weeks": weeks, "drivers": drivers, "story": story, "sql": [WEEKLY_SQL, DRIVER_SQL]}


def roadmap(db, weights, items):
    latest = dict(db.execute("SELECT topic, tickets FROM weekly WHERE week = 3").fetchall())
    top_volume = max(latest.values())
    top_revenue = max(i["revenue"] for i in data.ROADMAP)
    total = sum(weights.values()) or 1
    out = []
    for item in items:
        volume = latest.get(item["topic"], 0)
        score = (weights["volume"] * volume / top_volume + weights["impact"] * item["impact"] / 5
                 + weights["revenue"] * item["revenue"] / top_revenue) / total
        out.append({**item, "volume": volume, "score": round(100 * score)})
    return sorted(out, key=lambda i: (i["stage"] == "Declined", -i["score"]))


def product_brief(item):
    quotes = [c for c in data.CONVERSATIONS if c["topic"] == item["topic"]]
    weekly = [row[0] for row in data.TRAFFIC[item["topic"]]]
    return {"title": item["title"], "volume": f"{weekly[-1]} tickets last week, up from {weekly[0]} three weeks before",
            "impact": f"${item['revenue']:,} monthly revenue at risk",
            "example": f"{quotes[0]['id']}: \"{quotes[0]['lines'][0][1]}\"", "recommended_fix": item["requirement"]}
