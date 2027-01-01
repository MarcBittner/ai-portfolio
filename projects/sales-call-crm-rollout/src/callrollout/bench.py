"""The labelled calls, the recorded model runs, and runs a reader adds."""
import csv
import io
from functools import lru_cache
from importlib.resources import files

import yaml

from . import check, rules

DATA = files(__package__) / "data"
PROMPT = (DATA / "prompt.txt").read_text(encoding="utf8")
RUN_LIMIT = 200_000


class BadRun(ValueError):
    pass


@lru_cache
def calls() -> dict[str, dict]:
    out = {}
    for c in yaml.safe_load((DATA / "calls.yaml").read_text(encoding="utf8")):
        truth = dict(zip(rules.FIELDS, map(str, c["answers"]), strict=True))
        out[c["id"]] = {"id": c["id"], "date": c["date"], "text": c["text"].strip(), "truth": truth}
    return out


def judge(raw: dict[tuple[str, str], tuple[str, str | None]]) -> dict:
    """Check every answer, then compare what is left with the label."""
    answers, states, stopped = {}, {f: [] for f in rules.FIELDS}, 0
    for c in calls().values():
        row = answers[c["id"]] = {}
        for f in rules.FIELDS:
            value, quote = raw.get((c["id"], f), ("", ""))
            value = check.clean(f, value)
            why = check.problem(f, value, quote, c["text"], c["date"]) if value else ""
            stopped += bool(why)
            state = check.state("" if why else value, c["truth"][f])
            states[f].append(state)
            row[f] = {"value": value, "quote": quote or "", "stopped": why, "state": state}
    return {"answers": answers, "states": states, "stopped": stopped}


@lru_cache
def sources() -> dict[str, dict]:
    ruled = {(c["id"], f): got for c in calls().values() for f, got in rules.read(c["text"], c["date"]).items()}
    out = {"hand": judge({}), "rules": judge(ruled)}
    rows = list(csv.DictReader(io.StringIO((DATA / "recorded.csv").read_text(encoding="utf8"))))
    for model in ("small", "large"):
        out[model] = judge({(r["call"], r["field"]): (r["value"], r["quote"]) for r in rows if r["model"] == model})
    return out


def parse_run(text: str) -> dict:
    if not text.strip():
        raise BadRun("The run is empty. Paste a CSV with the columns call, field, value and, if you have it, quote.")
    if "\x00" in text:
        raise BadRun("The run is not plain text.")
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")))
    raw: dict[tuple[str, str], tuple[str, str | None]] = {}
    try:
        head = [h.strip().lower() for h in next(reader)]
        if not {"call", "field", "value"} <= set(head):
            raise BadRun("The first line must name the columns call, field, value and, if you have it, quote.")
        at = {h: head.index(h) for h in ("call", "field", "value", "quote") if h in head}
        for row in reader:
            if not any(x.strip() for x in row):
                continue
            where = f"line {reader.line_num}"
            if len(row) != len(head):
                raise BadRun(f"{where} has {len(row)} columns, the first line has {len(head)}. "
                             "Put quotes around text with a comma.")
            key = (row[at["call"]].strip().upper(), row[at["field"]].strip().lower())
            if key[0] not in calls():
                raise BadRun(f"{where}: there is no call {key[0][:20]!r}. Calls run from C01 to C40.")
            if key[1] not in rules.FIELDS:
                raise BadRun(f"{where}: there is no field {key[1][:40]!r}. Fields are {', '.join(rules.FIELDS)}.")
            if key in raw:
                raise BadRun(f"{where}: {key[0]} {key[1]} is answered twice.")
            raw[key] = (row[at["value"]].strip(), row[at["quote"]].strip() if "quote" in at else None)
    except csv.Error as e:
        raise BadRun(f"line {reader.line_num} is not valid CSV: {e}.") from e
    if not raw:
        raise BadRun("The run has a first line but no answers.")
    return {**judge(raw), "quotes": "quote" in at, "missing": len(calls()) * len(rules.FIELDS) - len(raw)}
