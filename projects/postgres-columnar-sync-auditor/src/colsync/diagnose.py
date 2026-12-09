"""Model proposes a cause and writes the review; code decides whether to believe either."""

from __future__ import annotations

import json
import re

from . import llm

CAUSES = {
    "healthy": "no defect: warehouse matches source",
    "deletes_dropped": "the loader ignores DELETE changes, so removed rows stay in the warehouse",
    "replay_duplicated": "a redelivered batch was appended again instead of merged by key",
    "toast_nulled": "unchanged large values in UPDATEs were written as NULL",
    "column_not_replicated": "a column added in Postgres is not carried by the loader",
}
SYMPTOMS = {
    "healthy": "everything agrees",
    "deletes_dropped": "ids only in warehouse",
    "replay_duplicated": "ids appearing twice",
    "toast_nulled": "rows of an existing column are NULL in the warehouse",
    "column_not_replicated": "a whole column is absent from the warehouse",
}
REPAIRS = {
    "deletes_dropped": "Apply DELETE changes as tombstones, then recopy the table",
    "replay_duplicated": "Merge by key and skip changes at or below the watermark, then recopy",
    "toast_nulled": "Carry unchanged values forward from the previous row version, then recopy",
    "column_not_replicated": "Evolve the warehouse schema from the change stream, then recopy",
}
_BLAME = re.compile(
    r"\b(careless|negligen\w*|blame[ds]?|fault of|human error|should have known|forgot)\b", re.I)


_SAMPLES = re.compile(r" \[[\d, ]*\]")


def findings(items: list[dict]) -> list[dict]:
    """The evidence that shows a symptom. A small model reads zero counts, log lines and
    sample row keys as signals, so they stay on the page and out of the prompt."""
    return [{"id": i["id"], "text": _SAMPLES.sub("", i["text"])} for i in items
            if not i["text"].startswith("sync log")
            and not i["text"].endswith((": none", ": 0 []"))]


def verdict(report: dict) -> str:
    if report["clean"]:
        return "healthy"
    if report["missing_columns"]:
        return "column_not_replicated"
    if report["duplicates"]:
        return "replay_duplicated"
    if report["extra"]:
        return "deletes_dropped"
    if any(c["to_null"] for c in report["columns"]):
        return "toast_nulled"
    return "unknown"


def _json(text: str) -> dict:
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON object in the model reply")
    # Small models often trail an extra brace or a remark after the object.
    return json.JSONDecoder().raw_decode(text[start:])[0]


def diagnose(report: dict, items: list[dict], visitor: str = "", chat=None) -> dict:
    truth = verdict(report)
    cited = [i["id"] for i in items if _supports(truth, i["text"])]
    out = {"cause": truth, "meaning": CAUSES.get(truth, "not a known defect"),
           "verified_evidence": cited, "repair": REPAIRS.get(truth)}
    system = ("You debug a Postgres to Parquet sync. Reply with one JSON object only: "
              '{"cause": <one key>, "evidence": ["E1"], "why": <one sentence>}. "evidence" lists '
              "the labels (E1, E2, ...) of the lines that show the cause. Causes: "
              + "; ".join(f"{k} = {v}. Symptom: {SYMPTOMS[k]}" for k, v in CAUSES.items()))
    prompt = "\n".join(f"{i['id']} {i['text']}" for i in findings(items))
    try:
        reply = (chat or llm.chat)(system, prompt, visitor=visitor, max_tokens=110)
    except llm.GatewayUnavailable as exc:
        out["model"] = {"status": "unavailable", "detail": str(exc)}
        return out
    model = {"tier": reply["tier"], "name": reply["model"], "label": reply["label"],
             "raw": reply["text"]}
    try:
        data = _json(reply["text"])
        cause = data.get("cause")
        ids = [str(e) for e in data.get("evidence") or []]
        unknown = [e for e in ids if e not in {i["id"] for i in items}]
        model.update(cause=cause, evidence=ids, why=str(data.get("why", "")))
        if cause not in CAUSES:
            model.update(status="rejected", detail="cause is not one of the allowed values")
        elif unknown:
            model.update(status="rejected", detail=f"cites evidence that does not exist: {unknown}")
        elif cause != truth:
            model.update(status="rejected", detail=f"the checks show {truth}, not {cause}")
        elif cited and not set(ids) & set(cited):
            model.update(status="rejected", detail="cites no evidence that supports the cause")
        else:
            model.update(status="verified", detail="matches the deterministic checks")
    except (ValueError, TypeError, AttributeError) as exc:
        model.update(status="rejected", detail=f"unreadable reply: {exc}")
    out["model"] = model
    return out


def _supports(cause: str, text: str) -> bool:
    return {
        "deletes_dropped": text.startswith(("ids only in warehouse", "row count")),
        "replay_duplicated": text.startswith(("ids appearing twice", "row count")),
        "toast_nulled": text.startswith("column ") and "NULL" in text,
        "column_not_replicated": text.startswith("columns absent"),
        "healthy": text.startswith("row count"),
    }.get(cause, False)


def check_review(text: str, items: list[dict]) -> list[str]:
    known = set(re.findall(r"\d+", " ".join(i["text"] for i in items)))
    problems = []
    invented = sorted({n for n in re.findall(r"\d+", text) if n not in known})
    if invented:
        problems.append(f"numbers not in the evidence: {', '.join(invented)}")
    blame = sorted({m.lower() for m in _BLAME.findall(text)})
    if blame:
        problems.append(f"blaming language: {', '.join(blame)}")
    return problems


def template_review(cause: str, report: dict) -> str:
    return (f"What happened: the warehouse copy of orders disagreed with Postgres "
            f"({report['source_rows']} source rows, {report['target_rows']} warehouse rows). "
            f"Contributing factor: {CAUSES.get(cause, cause)}. "
            f"Follow-up: {REPAIRS.get(cause, 'investigate')}; keep value checksums in the "
            "release gate, because row counts alone do not catch every defect.")


def review(cause: str, report: dict, items: list[dict], visitor: str = "", chat=None) -> dict:
    system = ("You write blameless post-incident reviews. Answer with one plain paragraph of "
              "three sentences: what was observed, which system behaviour caused it, and what "
              "we will change. No lists, headings or numbering. Never blame a person.")
    seen = "; ".join(i["text"] for i in findings(items))
    prompt = (f"Observed: {seen}. System behaviour: {CAUSES.get(cause, cause)}. "
              f"Change: {REPAIRS.get(cause, '')}.")
    fallback = template_review(cause, report)
    try:
        reply = (chat or llm.chat)(system, prompt, visitor=visitor, max_tokens=140)
    except llm.GatewayUnavailable as exc:
        return {"text": fallback, "source": "template", "detail": f"model unavailable: {exc}"}
    problems = check_review(reply["text"], items)
    if problems:
        return {"text": fallback, "source": "template", "rejected_draft": reply["text"],
                "detail": "model draft rejected: " + "; ".join(problems),
                "tier": reply["tier"]}
    return {"text": reply["text"].strip(), "source": "model", "tier": reply["tier"],
            "model": reply["model"], "label": reply["label"],
            "detail": "passed the number and wording checks"}
