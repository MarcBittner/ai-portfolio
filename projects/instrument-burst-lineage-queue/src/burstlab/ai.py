"""The model words the answer; code decides whether the wording may be shown."""

import re

from . import llm

ID = re.compile(r"\b[SAPRL]-\d{3}\b")
NUM = re.compile(r"\d+(?:\.\d+)?")

SYSTEM = ("You answer a lab scientist's question using only the records given. Two short "
          "sentences. Cite record ids like [R-120]. Add no numbers of your own.")
NOTE_SYSTEM = ("Write a short incident note covering every finding, one sentence each, with its "
               "number and its fix. Use only the numbers given.")


def check_answer(text: str, records: list[dict]) -> list[str]:
    allowed = {r["id"] for r in records}
    cited = set(ID.findall(text))
    problems = []
    if not cited:
        problems.append("cites no record")
    if cited - allowed:
        problems.append("cites records outside this user's trace: " +
                        ", ".join(sorted(cited - allowed)))
    known = set(NUM.findall(" ".join(r["label"] for r in records if r["id"] in cited)))
    extra = set(NUM.findall(ID.sub("", text))) - known
    if extra:
        problems.append("states numbers not in the cited records: " + ", ".join(sorted(extra)))
    failed = [r for r in records if "QC failed" in r["label"]]
    if failed and re.search(r"all (?:results |tests )?(?:have )?passed", text, re.I):
        problems.append("says everything passed while a result failed QC")
    return problems


def template_answer(records: list[dict]) -> str:
    results = [r for r in records if r["kind"] == "result"]
    if not results:
        return "No results are recorded for this item yet."
    return " ".join(f"{r['label']} [{r['id']}]." for r in results)


def answer(question: str, records: list[dict], visitor: str = "", use_model: bool = True) -> dict:
    if not records:
        return {"answer": "No records you are allowed to read. The model was not called.",
                "written_by": "code", "rejected": None}
    out = {"answer": template_answer(records), "written_by": "code", "rejected": None}
    if not use_model:
        return out
    context = "\n".join(f"[{r['id']}] {r['kind']}: {r['label']}" for r in records)
    try:
        reply = llm.chat(SYSTEM, f"Records:\n{context}\n\nQuestion: {question}", 90, visitor)
    except llm.Unavailable as e:
        out["note"] = f"model unavailable ({e}); showing the answer written by code"
        return out
    problems = check_answer(reply.text, records)
    if problems:
        out["rejected"] = {"text": reply.text, "problems": problems, "model": reply.source}
        return out
    return {"answer": reply.text.strip(), "written_by": reply.source, "rejected": None}


def check_note(text: str, findings: list[dict]) -> list[str]:
    known = set(NUM.findall(" ".join(f"{f['fact']} {f['cause']} {f['fix']}" for f in findings)))
    said = set(NUM.findall(text.replace(",", "")))
    problems = []
    if said - known:
        problems.append("states numbers the run did not produce: " +
                        ", ".join(sorted(said - known)))
    missed = [f["fact"] for f in findings if not set(NUM.findall(f["fact"])) & said]
    if missed:
        problems.append("leaves out: " + "; ".join(missed))
    return problems


def incident_note(findings: list[dict], visitor: str = "") -> dict:
    if not findings:
        return {"note": "No incident: nothing lost, nothing duplicated, users not delayed.",
                "written_by": "code", "rejected": None}
    template = " ".join(f"{f['fact']}: {f['cause']}. Fix: {f['fix']}." for f in findings)
    out = {"note": template, "written_by": "code", "rejected": None}
    try:
        facts = "\n".join(f"- {f['fact']}. Cause: {f['cause']}. Fix: {f['fix']}." for f in findings)
        reply = llm.chat(NOTE_SYSTEM, facts, 200, visitor)
    except llm.Unavailable as e:
        out["unavailable"] = str(e)
        return out
    problems = check_note(reply.text, findings)
    if problems:
        out["rejected"] = {"text": reply.text, "problems": problems, "model": reply.source}
        return out
    return {"note": reply.text.strip(), "written_by": reply.source, "rejected": None}


