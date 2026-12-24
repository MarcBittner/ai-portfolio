"""Asks a model for the repair SQL. Code decides whether it may be used."""
import os
import re
import threading
import time

import httpx

from .bundle import Release
from .plan import bridge
from .queries import check
from .rehearse import statement_problems
from .schema import Schema
from .sqltext import NotRead, SqlError, statements

CALLS_PER_HOUR = 60
TIMEOUT_SECONDS = 25
SYSTEM = """You repair a live MySQL 8.0 database so that an older application release can run again while the newer one
still runs. Answer with SQL only, no explanation. Rules: only ALTER TABLE statements; never drop or rename anything;
every statement ends with ALGORITHM=INSTANT, or ALGORITHM=INPLACE, LOCK=NONE where INSTANT is impossible; every statement
of both releases must run afterwards."""

_calls: list[float] = []
_lock = threading.Lock()


def review(r: Release, sql: str) -> list[dict]:
    """The checks every repair has to pass, whoever wrote it."""
    schema, out = r.after.copy(), []
    refused, kinds, costly = [], [], []
    found = statements(sql)
    for s in found:
        if not (len(s.tokens) > 1 and s.tokens[0].word("ALTER") and s.tokens[1].word("TABLE")):
            kinds.append(f"line {s.line} is not ALTER TABLE")
        try:
            change = schema.apply(s)
        except SqlError as e:
            refused.append(f"line {s.line}: {e.code} {e.message}")
            continue
        except (NotRead, IndexError, ValueError, AttributeError) as e:
            refused.append(f"line {s.line}: not understood, {e}")
            continue
        kinds += [f"{t}.{c} is dropped" for t, c in change.dropped]
        kinds += [f"{t}.{a} is renamed" for t, a, b in change.renamed if a.lower() != b.lower()]
        kinds += [f"{t}.{c} loses {', '.join(v)}" for t, c, v in change.narrowed]
        if change.blocks_writes:
            costly.append(f"line {s.line} copies the table")
    if not found:
        refused.append("there is no SQL")
    out.append(_check("MySQL accepts every statement", refused))
    out.append(_check("Nothing is dropped, renamed or narrowed", kinds))
    out.append(_check("No table copy that blocks writes", costly))
    for version, name, queries in (("previous", "old", r.previous), ("current", "running", r.current)):
        bad = [f"{q.where}: {p['text']}" for q in queries for p in statement_problems(r, q, version, schema)
               if p["level"] == "broken"]
        out.append(_check(f"All {len(queries)} statements of the {name} release run", bad))
    return out


def _check(text: str, wrong: list[str]) -> dict:
    return {"text": text, "ok": not wrong, "detail": "; ".join(wrong[:3])}


def _prompt(r: Release) -> str:
    failing = [f"-- {p.code} {p.message}\n{q.statement.text};" for q in r.previous for p in _safe(r, q, r.after)]
    tables = {t for q in r.previous for t in (x.text for x in q.statement.tokens) if t in r.after.tables}
    described = "\n".join(f"{t}: " + ", ".join(c.name + " " + c.sql() for c in r.after.tables[t].columns)
                          for t in sorted(tables))
    renamed = "\n".join(f"{t}.{a} is now {t}.{b}" for change in r.up for t, a, b in change.renamed)
    running = "\n".join(q.statement.text + ";" for q in r.current)
    return (f"Tables now:\n{described}\n\nRenamed by the migration:\n{renamed or 'nothing'}\n\n"
            f"Statements of the older release that fail now:\n{chr(10).join(failing)}\n\n"
            f"Statements of the newer release that must keep running:\n{running}")[:24000]


def _safe(r: Release, q, schema: Schema) -> list:
    try:
        return check(q.statement, schema, r.settings["strict_sql"])
    except NotRead:
        return []


def _allowed() -> bool:
    with _lock:
        now = time.monotonic()
        _calls[:] = [t for t in _calls if now - t < 3600]
        if len(_calls) >= CALLS_PER_HOUR:
            return False
        _calls.append(now)
        return True


def gateway(messages: list[dict]) -> tuple[str, str]:
    reply = httpx.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", timeout=TIMEOUT_SECONDS,
                       json={"messages": messages, "max_tokens": 700}, headers={"user-agent": "rollback-path-planner"})
    reply.raise_for_status()
    d = reply.json()
    if d.get("x_tier") == "offline":
        raise ValueError("no model behind the gateway")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("model") or "language model"


def sql_in(text: str) -> str:
    fenced = re.search(r"```(?:sql)?\s*\n(.*?)```", text, re.DOTALL)
    return (fenced[1] if fenced else text).strip()[:20000]


def draft(r: Release, chat=None) -> dict:
    """Two tries for the model, the second with the errors of the first. Then the rules answer."""
    def rules(note: str, rejected: str = "") -> dict:
        sql = bridge(r)
        return {"sql": sql, "source": "rules", "label": "Planner rules, no model", "note": note, "rejected": rejected,
                "checks": review(r, sql) if sql else []}

    if not bridge(r):
        return rules("There is no failing statement that a change to the database can honestly repair.")
    if chat is None and not os.environ.get("LLM_GATEWAY_URL"):
        return rules("No model is connected, so the planner's own rules wrote this.")
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": _prompt(r)}]
    sql, wrong = "", []
    for _ in range(2):
        if chat is None and not _allowed():
            return rules("The hourly limit for model calls is used up, so the planner's own rules wrote this.")
        try:
            text, label = (chat or gateway)(messages)
            sql = sql_in(text)
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError, AttributeError):
            return rules("The model did not answer, so the planner's own rules wrote this.")
        checks = review(r, sql)
        wrong = [f"{c['text']}: {c['detail']}" for c in checks if not c["ok"]]
        if not wrong:
            return {"sql": sql, "source": "model", "label": label, "checks": checks, "rejected": "",
                    "note": "A model wrote this and it passed every check below."}
        messages += [{"role": "assistant", "content": sql},
                     {"role": "user", "content": "That was rejected.\n" + "\n".join(wrong) + "\nAnswer with corrected SQL."}]
    return rules("The model's SQL was rejected twice, so the planner's own rules wrote this. Reason: " + wrong[0], sql)
