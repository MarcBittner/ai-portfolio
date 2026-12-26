"""The model writes, the code decides. A sentence from the model is used only when every number in it passes the check."""

import json
import os
import re
import threading
import time
from collections import deque
from collections.abc import Callable

import httpx

from .check import Reader, check
from .read import sentences
from .tables import STATS, Tables
from .write import section, sentences_for

RULES = (
    "You write results sentences for a clinical study report. Use only the numbers given, exactly as given. Name the group for each number, "
    "and give the visit and the analysis set when there is one. Call a difference significant only when its p-value is below {alpha}. "
    "State results only: no opinion on safety, benefit or cause, and nothing about time, severity or subgroups that the cells do not hold. No headings, no lists."
)
CALLS, WINDOW = 40, 600
_recent: deque[float] = deque()
_lock = threading.Lock()
_slots = threading.Semaphore(3)


class NoModel(RuntimeError):
    pass


def gateway(system: str, prompt: str) -> tuple[str, str]:
    """Returns the model's text and its name. Raises NoModel with a reason that may be shown to the reader."""
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not url:
        raise NoModel("no model is connected")
    with _lock:
        now = time.monotonic()
        while _recent and now - _recent[0] > WINDOW:
            _recent.popleft()
        if len(_recent) >= CALLS:
            raise NoModel("the model has had its share of calls for now")
        _recent.append(now)
    if not _slots.acquire(timeout=5):
        raise NoModel("the model is busy")
    try:
        key = os.environ.get("LLM_GATEWAY_KEY", "")
        body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": 1800, "temperature": 0}
        if os.environ.get("LLM_MODEL"):
            body["model"] = os.environ["LLM_MODEL"]
        address = url + ("/chat/completions" if url.endswith("/v1") else "/v1/chat/completions")
        r = httpx.post(address, json=body, headers={"Authorization": f"Bearer {key}"} if key else {}, timeout=httpx.Timeout(25, connect=4))
        r.raise_for_status()
        data = r.json()
        if data.get("x_tier") == "offline":
            raise NoModel("no model is connected")
        return str(data["choices"][0]["message"]["content"]).strip(), str(data.get("x_label") or data.get("model") or "language model")[:60]
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError, AttributeError) as e:
        raise NoModel("the model did not answer") from e
    finally:
        _slots.release()


Chat = Callable[[str, str], tuple[str, str]]


def lines(t: Tables, measures: list[str]) -> str:
    out = []
    for m in measures:
        for c in t.of(m):
            out.append(f"Table {c.table}; {c.population}; {m}{'; ' + c.visit if c.visit else ''}; {c.arm}; {STATS[c.stat]}: {c.shown}{'%' if c.stat == 'pct' else ''}")
    return "\n".join(out)


def draft(t: Tables, alpha: float, chat: Chat = gateway) -> dict:
    try:
        text, name = chat(RULES.format(alpha=alpha), "Write one paragraph, one or two sentences for each result, in this order.\n\n" + lines(t, t.measures))
        text = " ".join(text.split())
        if not 40 < len(text) <= 8000:
            raise NoModel("the model's answer could not be used")
        return {"text": text, "by": "model", "name": name, "why": ""}
    except NoModel as e:
        return {"text": section(t), "by": "rules", "name": "", "why": str(e)}


def _answers(raw: str) -> dict[int, str]:
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    try:
        got = json.loads(m[0]) if m else {}
    except ValueError:
        return {}
    return {int(k): " ".join(v.split()) for k, v in got.items() if str(k).isdigit() and isinstance(v, str)} if isinstance(got, dict) else {}


def _levels(t: Tables, chunks: list[str], alpha: float) -> list[list[dict]]:
    reader = Reader(t, alpha)
    return [[reader.sentence(s) for s in sentences(c)] for c in chunks]


def _wrong(rows: list[dict]) -> bool:
    return any(r["level"] == "wrong" for r in rows)


def _from_tables(t: Tables, row: dict) -> str:
    """The plain sentence for a faulty one, no wider than the fault. Empty when the tables hold nothing to put there."""
    bad = [f for f in row["findings"] if f["level"] == "wrong"]
    if all(f["kind"] in ("judgement", "no source") for f in bad) and not any(f["cell"] for f in row["findings"]):
        return ""
    ids = [f["cell"].split("|") for f in bad if f["cell"]] or [f["cell"].split("|") for f in row["findings"] if f["cell"]]
    out = []
    for m in dict.fromkeys([i[1] for i in ids] or row["measures"]):
        stats = {i[4] for i in ids if i[1] == m}
        compared = bool(stats) and stats <= {"p", "diff", "ci_low", "ci_high"}
        only = {i[3] for i in ids if i[1] == m} if compared else None
        out += sentences_for(t, m, only, "compared" if compared else "levels")
    return " ".join(out)


def repair(t: Tables, text: str, alpha: float, chat: Chat = gateway) -> dict:
    """Rewrites the sentences the tables contradict. Sentences that only a person can settle are left alone."""
    chunks = sentences(text)
    before = _levels(t, chunks, alpha)
    todo = [i for i, rows in enumerate(before) if _wrong(rows)]
    changes = {i: {"before": chunks[i], "after": "", "by": "rules", "refused": ""} for i in todo}
    why, name = "", ""
    open_, state = list(todo), before
    for _ in range(2):
        if not open_:
            break
        ask = []
        for i in open_:
            faults = [f["text"] for r in state[i] for f in r["findings"] if f["level"] == "wrong"]
            measures = list(dict.fromkeys(m for r in before[i] for m in r["measures"]))
            ask.append(f"Sentence {i}: {chunks[i]}\nFaults: {' '.join(faults)}\nCells:\n{lines(t, measures) or 'none'}")
        try:
            raw, name = chat(RULES.format(alpha=alpha) + ' Answer with one JSON object: the sentence number as key, the corrected sentence as value. '
                             "Use an empty string when the cells support nothing.", "\n\n".join(ask))
        except NoModel as e:
            why = str(e)
            break
        answers = _answers(raw)
        still = []
        for i in open_:
            new = answers.get(i)
            measures = {m for r in before[i] for m in r["measures"]}
            if new is None or len(new) > 900:
                still.append(i)
                continue
            old, chunks[i] = chunks[i], new
            rows = _levels(t, chunks, alpha)
            named = {m for r in rows[i] for m in r["measures"]}
            sound = all(r["level"] == "ok" for r in rows[i]) and (named & measures if new else not any(f["cell"] for r in before[i] for f in r["findings"]))
            if sound:
                changes[i] |= {"after": new, "by": "model", "refused": ""}
            else:
                chunks[i] = old
                changes[i]["refused"] = new
                state = [*rows[:i], rows[i], *rows[i + 1:]]
                still.append(i)
        open_ = still
    for i in open_:
        chunks[i] = changes[i]["after"] = " ".join(dict.fromkeys(filter(None, (_from_tables(t, r) for r in before[i] if r["level"] == "wrong"))))
    text = " ".join(filter(None, chunks))
    added = []
    for gap in _gaps(check(t, text, alpha)):
        added += [s for s in gap(t) if s not in text]
    text = " ".join([text, *added]).strip()
    return {"text": text, "changes": list(changes.values()), "added": added, "why": why, "name": name}


def _gaps(result: dict) -> list[Callable[[Tables], list[str]]]:
    groups: dict[tuple[str, str], set[str]] = {}
    for g in result["left_out"]:
        stats = {c.split("|")[4] for c in g["cells"]}
        part = "compared" if stats <= {"p", "diff", "ci_low", "ci_high"} else "levels"
        groups.setdefault((g["measure"], part), set()).add(g["arm"])
    return [lambda t, m=m, part=part, arms=arms: sentences_for(t, m, arms, part) for (m, part), arms in groups.items()]
