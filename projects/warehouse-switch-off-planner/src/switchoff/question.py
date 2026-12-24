"""The question to a table's owner. A model may say in business words what the table holds; code writes every fact around it."""
import os
import re

import httpx

from .plan import Plan
from .sql import scan

MOST_WORDS = 45
USAGE = re.compile(r"\b(unused|used|uses?|using|nobody|no one|delet\w*|dropped|dropping|remov\w*|safe\w*|retir\w*|switch\w*|needs?|"
                   r"needed|obsolete|unnecessary|important|should|must|recommend\w*)\b", re.I)
SYSTEM = """You explain database tables to business people who do not read SQL.
From the SQL that fills one table, say in one or two plain sentences, at most 40 words, what one row stands for and what it shows.
Name only tables and columns that stand in the SQL. Use no number that is not in the SQL.
Say nothing about whether the table is used, needed or can go. Answer with the sentences only."""


def month_name(month: str) -> str:
    names = "January February March April May June July August September October November December".split()
    return f"{names[int(month[5:]) - 1]} {month[:4]}"


def join(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def sql_for(plan: Plan, table: str) -> str:
    return "\n\n".join(plan.e.jobs[j].text for j in plan.graph.makers.get(table, []))


def plain(name: str) -> str:
    return name.rsplit(".", 1)[-1].replace("_", " ")


def by_rule(plan: Plan, table: str) -> str:
    """The columns the job fills, read from its INSERT list."""
    makers = plan.graph.makers.get(table, [])
    if not makers:
        return "No job in the files fills it, so the SQL does not say what it holds."
    last = re.escape(table.rsplit(".", 1)[-1])
    m = re.search(rf"INSERT\s+(?:INTO\s+)?[\w\[\].]*{last}\]?\s*\(([^()]+)\)", sql_for(plan, table), re.I)
    if m:
        columns = [plain(c.strip(" []\n\t")) for c in m[1].split(",")]
        return f"Each row holds {join(columns[:8])}{' and more' if len(columns) > 8 else ''}."
    sources = sorted({r for j in makers for r in plan.e.jobs[j].sql.reads if r != table})
    return f"It is filled from {join(sources[:4])}." if sources else "The SQL that fills it names no source table."


def check(text: str, table: str, sql: str) -> list[str]:
    """What is wrong with the model's sentences; empty when they may be shown."""
    bad = []
    if not text.strip():
        return ["it is empty"]
    if len(text.split()) > MOST_WORDS:
        bad.append(f"it is longer than {MOST_WORDS} words")
    known = {w.lower() for w in re.findall(r"\w+", sql)} | set(re.findall(r"\w+", table))
    found = scan(sql)
    tables = found.reads | found.writes | {table}
    for name in re.findall(r"\b\w+(?:\.\w+)+\b", text):
        if not name[0].isdigit() and name.lower() not in tables:
            bad.append(f"it names {name}, which is not in the SQL")
    for name in re.findall(r"\b[A-Za-z]\w*_\w+\b", text):
        if name.lower() not in known:
            bad.append(f"it names {name}, which is not in the SQL")
    for n in re.findall(r"(?<![\w.])\d+(?:[.,]\d+)*(?!\w)", text):
        if n not in known:
            bad.append(f"it gives the number {n}, which is not in the SQL")
    if m := USAGE.search(text):
        bad.append(f"it says \u201c{m[0]}\u201d, and whether the table is needed is the owner's to say")
    if re.search(r"https?://|[<>{}\u0060*#]", text):
        bad.append("it holds a link or code")
    return list(dict.fromkeys(bad))


def ask_model(table: str, sql: str) -> str | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    headers = {"Authorization": f"Bearer {key}"} if (key := os.environ.get("LLM_API_KEY")) else {}
    try:
        r = httpx.post(f"{base}/v1/chat/completions", timeout=25, headers=headers, json={
            "model": os.environ.get("LLM_MODEL", "default"), "temperature": 0, "messages": [
                {"role": "system", "content": SYSTEM}, {"role": "user", "content": f"Table: {table}\n\nSQL:\n{sql[:12000]}"}]})
        r.raise_for_status()
        answer = r.json()
        if answer.get("x_tier") == "offline":
            return None
        return " ".join(answer["choices"][0]["message"]["content"].split())
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return None


def write(plan: Plan, table: str) -> dict:
    sql = sql_for(plan, table)
    said = ask_model(table, sql) if sql else None
    wrong = check(said, table, sql) if said is not None else []
    if said is not None and not wrong:
        source, holds = "model", said
    else:
        source, holds = ("rejected" if wrong else "rule"), by_rule(plan, table)
    return {"text": letter(plan, table, holds), "holds": holds, "source": source, "wrong": wrong,
            "asked": bool(os.environ.get("LLM_GATEWAY_URL")) and bool(sql)}


def letter(plan: Plan, table: str, holds: str) -> str:
    size = plan.e.tables[table].size_gb
    makers = plan.graph.makers.get(table, [])
    fate, before = plan.fate[table], plan.lost.get(table, [])
    along = [t for t, f in plan.fate.items() if f.follows == [table]]
    shared = [t for t, f in plan.fate.items() if table in f.follows and len(f.follows) > 1]
    filled = f"{join(makers)} still {'fills' if len(makers) == 1 else 'fill'} it"
    window = plan.window
    span = month_name(window[0]) if len(window) == 1 else f"{month_name(window[0])} to {month_name(window[-1])}"
    out = [f"Subject: May we leave {table} behind?", "",
           f"The old data warehouse is planned to be switched off on {day(plan.off)}. "
           f"{table} ({size:g} GB) is not on the list to move.", "",
           holds, "",
           f"{join(fate.stopped)} {'needs' if len(fate.stopped) == 1 else 'need'} it today, but the plan is to stop "
           f"{'that' if len(fate.stopped) == 1 else 'those'}." if fate.stopped else
           f"In the query log for {span} no report or person reads it" + (f", although {filled}." if makers else ".")]
    if before:
        out.append(f"Earlier months of the log show that {join(before)} {'needs' if len(before) == 1 else 'need'} it.")
    if fate.ask:
        out.append(f"The log cannot show every table for {join(fate.ask)}, because that SQL is put together as it runs.")
    if along:
        one = len(along) == 1
        out.append(f"If it stays behind, so {'does' if one else 'do'} {join(along)}, "
                   f"which {'has' if one else 'have'} no other use left.")
    if shared:
        one = len(shared) == 1
        out.append(f"{join(shared)} also {'fills' if one else 'fill'} other tables, "
                   f"so {'it' if one else 'each'} stays behind only if those owners agree too.")
    out += ["", "Does anyone need it, perhaps once a year or for an audit? "
            "Please answer \u201cleave it\u201d or \u201ckeep it\u201d, and say what it is for."]
    return "\n".join(out)


def day(d) -> str:
    return f"{month_name(d.isoformat()[:7])[:-5]} {d.day}, {d.year}"
