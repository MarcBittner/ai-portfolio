"""Reads a table with both models' answers, one line for each chart and question."""

import csv
import io
import re

from pydantic import ValidationError

from .models import MAX_CASES, Case, Desk, Question, Settings

NEEDED = ("chart", "question", "harmful", "current", "candidate")
OPTIONAL = ("text", "answer")
MAX_ROWS = 20_000

EXAMPLE = """chart,question,harmful,current,candidate,text,answer
C-1,Fall risk today,no,yes,no,"Got up twice alone last night, dizzy after the new pill.",
C-2,Fall risk today,no,yes,yes,,
C-3,Fall risk today,no,no,yes,"Walks 200 feet without help, no fall this month.",no
C-4,Fall risk today,no,no,no,,
"""


class BadTable(ValueError):
    pass


def from_table(text: str, settings: Settings) -> Desk:
    lines = text.lstrip("\ufeff").strip("\r\n")
    if not lines.strip():
        raise BadTable("The table is empty.")
    head = lines.splitlines()[0]
    reader = csv.DictReader(io.StringIO(lines), delimiter=max(",;\t", key=head.count), restkey="_more", restval="")
    reader.fieldnames = [(f or "").strip().lower() for f in reader.fieldnames or []]
    for column in NEEDED:
        if column not in reader.fieldnames:
            raise BadTable(f"The table has no column {column!r}.")
    found: dict[str, dict] = {}
    try:
        for n, r in enumerate(reader):
            where = f"line {reader.line_num}"
            if n >= MAX_ROWS:
                raise BadTable(f"The table holds at most {MAX_ROWS:,} lines.")
            if r.get("_more"):
                raise BadTable(f"{where}: more cells than columns.")
            r = {k: (v or "").strip() for k, v in r.items() if k != "_more"}
            if not any(r.values()):
                continue
            for column in ("chart", "question"):
                if not r[column]:
                    raise BadTable(f"{where}: {column} is empty.")
                if len(r[column]) > 120:
                    raise BadTable(f"{where}: {column} is longer than 120 characters.")
            for column in ("harmful", "current", "candidate"):
                r[column] = r[column].lower()
                if r[column] not in ("yes", "no"):
                    raise BadTable(f"{where}: {column} must be yes or no.")
            answer = r.get("answer", "").lower() or None
            if answer not in (None, "yes", "no", "unclear"):
                raise BadTable(f"{where}: answer must be yes, no, unclear or empty.")
            if len(r.get("text", "")) > 6000:
                raise BadTable(f"{where}: text is longer than 6,000 characters.")
            q = found.setdefault(r["question"], {"harmful": r["harmful"], "charts": set(), "cases": []})
            if q["harmful"] != r["harmful"]:
                raise BadTable(f"{where}: the harmful answer of {r['question']!r} differs from the lines above.")
            if r["chart"] in q["charts"]:
                raise BadTable(f"{where}: chart {r['chart']} is listed twice for {r['question']!r}.")
            q["charts"].add(r["chart"])
            if r["current"] != r["candidate"]:
                q["cases"].append(Case(id=r["chart"], text=r.get("text", ""), current=r["current"], candidate=r["candidate"], answer=answer))
                if len(q["cases"]) > MAX_CASES:
                    raise BadTable(f"{where}: at most {MAX_CASES} disagreements for each question. Use a smaller random set of charts.")
    except csv.Error:
        raise BadTable("This could not be read as a table.") from None
    questions = [Question(id=f"{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:32] or 'question'}-{n}", name=name, harmful=q["harmful"],
                          charts=len(q["charts"]), cases=q["cases"]) for n, (name, q) in enumerate(found.items(), 1)]
    try:
        return Desk(questions=questions, settings=settings.model_copy(update={"limit_moved": False}))
    except ValidationError:
        raise BadTable("A table holds 1 to 8 questions.") from None
