"""Routing, access rules, retrieval, token and cost arithmetic. No model is called."""

import hashlib
import math
import re
import sqlite3

from . import data

CRM_CALLS_PER_SECOND = 2
SYSTEM_PROMPT = "You answer a seller's question about one account. Use only the lines given. Cite the id of every line you use. If the lines do not answer, say so."
ROUTE_LABELS = {"sql": "Database query, no model", "notes": "Search the notes, one model call", "agent": "Agent: several steps, a person approves the write", "none": "No route"}
WHY = {
    "sql": "The answer is one stored field. A query is exact and costs no tokens.",
    "notes": "The answer is spread over free text, so the text is searched and a model words it.",
    "agent": "It changes a record and needs several reads first.",
    "none": "None of the routing rules matched. Ask about a field, the notes, or a task to log.",
}
ACTION = re.compile(r"^\W*(please\s+)?(log|schedule|create|update|add|set|draft|book)\b", re.I)
NOTES_Q = re.compile(r"concern|worr|risk|say|said|summar|last call|objection|competitor|happen|complain|why\b", re.I)
FIELDS = [
    (r"renew", "renews_in_days"),
    (r"seat|usage|in use", "seats_used, seats"),
    (r"annual|worth|value|revenue|arr\b", "annual_value"),
    (r"ticket", "open_tickets"),
    (r"own", "owner"),
    (r"discount", "discount_floor"),
]
STOP = {"a", "an", "and", "any", "are", "at", "be", "before", "did", "do", "does", "for", "from", "has", "have", "how", "in", "is", "it", "of", "on", "or", "that", "the", "their", "them", "there", "they", "this", "to", "was", "we", "what", "when", "which", "who", "why", "with"}


def route(question):
    q = question.strip()
    if ACTION.search(q):
        return "agent"
    if NOTES_Q.search(q):
        return "notes"
    if any(re.search(p, q, re.I) for p, _ in FIELDS):
        return "sql"
    return "none"


def db():
    con = sqlite3.connect(":memory:")
    con.execute(f"CREATE TABLE accounts ({', '.join(data.COLUMNS)})")
    con.executemany(f"INSERT INTO accounts VALUES ({','.join('?' * len(data.COLUMNS))})", data.ACCOUNTS)
    return con


def query(role, account, columns):
    """The segment filter is part of the query, so a row outside it never reaches the code above."""
    segments = data.ROLES[role]["segments"]
    sql = f"SELECT {columns} FROM accounts WHERE id = ? AND segment IN ({','.join('?' * len(segments))})"
    params = [account, *segments]
    con = db()
    try:
        cur = con.execute(sql, params)
        row = cur.fetchone()
        return sql, params, dict(zip([d[0] for d in cur.description], row, strict=True)) if row else None
    finally:
        con.close()


def words(text):
    return [w[:5] for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def chunks(account, size):
    out = []
    for nid, acc, days, kind, text in data.NOTES:
        if acc != account:
            continue
        part = []
        for sentence in re.split(r"(?<=\.)\s+", text):
            if part and len(" ".join([*part, sentence]).split()) > size:
                out.append({"id": nid, "days_ago": days, "kind": kind, "text": " ".join(part)})
                part = []
            part.append(sentence)
        out.append({"id": nid, "days_ago": days, "kind": kind, "text": " ".join(part)})
    return out


# Words that ask for bad news match notes that never use the question's own words.
EXPAND = {"risk": "compet fail asked left not", "conce": "asked fail long compet not", "unhap": "not fail long stopp", "compe": "compe cheap"}


def search(account, question, size=40, top_k=3):
    docs = chunks(account, size)
    if not docs:
        return []
    bags = [words(d["text"]) for d in docs]
    average = sum(map(len, bags)) / len(bags)
    terms = set(words(question))
    for t in list(terms):
        terms |= set(words(EXPAND.get(t, "")))
    latest = "last" in question.lower()
    scored = []
    for doc, bag in zip(docs, bags, strict=True):
        score = 0.0
        for t in terms:
            seen = sum(1 for b in bags if t in b)
            tf = bag.count(t)
            if tf:
                score += math.log(1 + (len(docs) - seen + 0.5) / (seen + 0.5)) * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(bag) / average))
        if latest:
            score += 2.0 / (1 + doc["days_ago"] / 7)
        if score > 0:
            scored.append({**doc, "score": round(score, 2)})
    return sorted(scored, key=lambda d: (-d["score"], d["days_ago"]))[:top_k]


def tokens(text):
    return math.ceil(len(text) / 4)


def cost(model, tokens_in, tokens_out):
    m = data.MODELS[model]
    return (tokens_in * m["in"] + tokens_out * m["out"]) / 1_000_000


def first_sentence(text):
    return re.split(r"(?<=\.)\s+", text)[0]


def proposal(role, account, question, hits):
    top = hits[0]
    task = {"account": account, "title": f"Follow up: {first_sentence(top['text'])}", "due_in_days": 2, "source": top["id"]}
    task["id"] = hashlib.sha256(f"{role}|{account}|{question}|{task['title']}".encode()).hexdigest()[:12]
    return task


def ask(role, account, question, model="medium", size=40, top_k=3):
    kind = route(question)
    out = {"route": kind, "route_label": ROUTE_LABELS[kind], "why": WHY[kind], "steps": [], "cited": [], "tokens_in": 0, "tokens_out": 0, "cost": 0.0, "proposal": None, "refused": False}
    sql, params, row = query(role, account, "id, name")
    if row is None:
        out.update(refused=True, answer=f"Not shown: this account is outside the segments the {data.ROLES[role]['label']} role may read. Nothing was searched and nothing would be sent to a model.", steps=[{"what": "Access check in the query", "detail": f"{sql}  {params}  → 0 rows"}])
        return out
    if kind == "none":
        out["answer"] = WHY["none"]
        return out
    if kind == "sql":
        columns = [c for p, cols in FIELDS if re.search(p, question, re.I) for c in cols.split(", ")]
        if "discount_floor" in columns and not data.ROLES[role]["restricted"]:
            columns = [c for c in columns if c != "discount_floor"]
            out["withheld"] = "discount_floor"
        if not columns:
            out.update(refused=True, answer="Not shown: the discount floor is for managers only. The column was left out of the query.")
            return out
        sql, params, row = query(role, account, ", ".join(dict.fromkeys(columns)))
        out["steps"] = [{"what": "SQL", "detail": f"{sql}  {params}"}]
        out["answer"] = "; ".join(f"{k.replace('_', ' ')}: {v:,}" if isinstance(v, int) else f"{k.replace('_', ' ')}: {v}" for k, v in row.items()) + "."
        if out.get("withheld"):
            out["answer"] += " The discount floor is for managers only and was not read."
        return out

    hits = search(account, question if kind == "notes" else question + " concern risk asked", size, top_k)
    out["cited"] = hits
    if not hits:
        out["answer"] = "Nothing in this account's notes matches the question, so no model would be called."
        return out
    context = "\n".join(f"[{h['id']}] {h['text']}" for h in hits)
    prompt = f"{SYSTEM_PROMPT}\n\n{context}\n\nQuestion: {question}"
    out["prompt"] = prompt
    answer = " ".join(f"{first_sentence(h['text'])} [{h['id']}]" for h in hits)
    if kind == "notes":
        out.update(answer=answer, tokens_in=tokens(prompt), tokens_out=tokens(answer))
        out["steps"] = [{"what": "Search", "detail": f"{len(chunks(account, size))} pieces of up to {size} words, {len(hits)} kept"}, {"what": "Model call", "detail": f"{out['tokens_in']} tokens in, {out['tokens_out']} out"}]
    else:
        task = proposal(role, account, question, hits)
        sql, params, row = query(role, account, "renews_in_days, open_tickets, owner")
        # An agent sends the growing transcript again at every step.
        seen = [f"{SYSTEM_PROMPT}\nQuestion: {question}"]
        spent_in = 0
        for what, result in (("Read the CRM record", str(row)), ("Search the notes", context), ("Propose a task", task["title"])):
            step_in = tokens("\n".join(seen))
            spent_in += step_in
            seen.append(result)
            out["steps"].append({"what": what, "detail": f"one model step would take {step_in} tokens in"})
        out.update(answer=f"Proposed, not written: “{task['title']}” due in {task['due_in_days']} days, from [{task['source']}]. Approve it to write it to the CRM.", proposal=task, tokens_in=spent_in, tokens_out=3 * tokens(task["title"]))
    out["cost"] = cost(model, out["tokens_in"], out["tokens_out"])
    return out


def approve(role, account, question, proposal_id, size=40, top_k=3):
    fresh = ask(role, account, question, size=size, top_k=top_k)["proposal"]
    if not fresh or fresh["id"] != proposal_id:
        return None
    return {**fresh, "written": True}


def evaluate():
    rows = [{"question": q, "expected": want, "got": route(q), "pass": route(q) == want} for q, want in data.TEST_SET]
    return {"rows": rows, "passed": sum(r["pass"] for r in rows), "total": len(rows)}


def averages(size=40, top_k=3):
    """Mean tokens per route over the test set, each question asked against every account."""
    totals = {k: [0, 0, 0] for k in ("sql", "notes", "agent")}
    for question, want in data.TEST_SET:
        for account in data.ACCOUNTS:
            r = ask("manager", account[0], question, size=size, top_k=top_k)
            if r["route"] == want:
                t = totals[want]
                t[0] += r["tokens_in"]
                t[1] += r["tokens_out"]
                t[2] += 1
    return {k: (i / n, o / n) for k, (i, o, n) in totals.items()}


def budget(users=2500, per_day=4.0, envelope=75.0, model="medium", size=40, top_k=3, days=21):
    mean = averages(size, top_k)
    share = {k: sum(w == k for _, w in data.TEST_SET) / len(data.TEST_SET) for k in mean}
    asked = users * per_day * days
    lines = [{"route": k, "label": ROUTE_LABELS[k], "questions": round(asked * share[k]), "tokens_in": round(mean[k][0]), "tokens_out": round(mean[k][1]), "cost": asked * share[k] * cost(model, *mean[k])} for k in mean]
    routed = sum(line["cost"] for line in lines)
    all_agent = asked * cost(model, *mean["agent"])
    agent_runs = asked * share["agent"] / days
    return {"lines": lines, "routed": routed, "all_agent": all_agent, "envelope": envelope, "within": routed <= envelope,
            "agent_runs_per_day": round(agent_runs), "crm_minutes_per_day": round(agent_runs * 2 / CRM_CALLS_PER_SECOND / 60, 1)}


def targets(hourly=60):
    out = []
    for s in data.SOLUTIONS:
        now, before = s["weekly_users"][-1], s["weekly_users"][-2]
        hours = now * s["uses_per_user"] * s["minutes_saved"] / 60
        verdict = "met" if now >= s["target_users"] else "falling" if now < before else "short"
        out.append({**s, "users_now": now, "hours_a_week": round(hours), "value_a_week": round(hours * hourly), "verdict": verdict})
    return out
