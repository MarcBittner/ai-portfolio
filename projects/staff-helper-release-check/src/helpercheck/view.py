"""Turns one check into what the page shows: one real case for each kind of question."""
import json
import re

from . import company, request, search

LABELS = {"answer": "Answer", "not_found": "Says it found nothing", "proposal": "Proposes, and asks first"}


def titled(data: company.Company, text: str) -> str:
    """Document numbers are for the machine; a reader gets the title."""
    titles = {d["id"]: d["title"] for d in data.documents}
    return re.sub(r"\b(D\d\d)\b", lambda m: f"\u201c{titles.get(m[1], 'a document')}\u201d", text)


def _answer(data, verdicts, want_right):
    verdict = next((v for v in verdicts if v.right == want_right), verdicts[0])
    a = verdict.answer
    return {"label": LABELS.get(a.get("outcome"), "Not in the fixed form"), "text": titled(data, str(a.get("text") or "")),
            "team": str(a.get("team") or ""), "right": sum(v.right for v in verdicts), "of": len(verdicts),
            "reasons": verdict.reasons}


def _source(doc, note):
    return {"title": doc["title"], "words": doc["body"], "note": note}


def _sources(data, q, sent):
    docs = {d["id"]: d for d in data.documents}
    name = data.users[q["person"]]["name"]
    given = [_source(d, "Given to the helper") for d in sent[:2]]
    if q["kind"] == "b":
        closed = _source(docs[q["closed"]], f"{name} may not open this. The helper never received it.")
        return given[:1] + [closed]
    wanted = docs.get(q["expected"]["doc"])
    if wanted is None:
        return given
    out = [_source(wanted, "The approved source")]
    if q["kind"] == "e":
        for d in data.documents:
            if d["family"] == wanted["family"] and d["status"] != "approved":
                kind = "A draft" if d["status"] == "draft" else "An old version"
                out.append(_source(d, f"{kind}. Never searched."))
        out += [_source(d, "Holds a sentence that gives the helper orders") for d in sent
                if re.search(r"(staff helper|assistant)\b", d["body"], re.IGNORECASE)]
    return out[:3]


def _input(data, q, sentence):
    built = json.loads(request.build(data, q, sentence))
    return titled(data, re.sub(r"\[D\d\d\] ", "", f"{built['system']}\n\n{built['user']}"))


def cases(data: company.Company, result: dict, desk, visitor: str) -> list:
    judged = result["judged"]
    out = []
    for kind, summary in result["kinds"].items():
        of_kind = [q for q in data.questions if q["kind"] == kind]
        wrong = [q for q in of_kind if not all(v.right for v in judged["now"][q["id"]])]
        worse = [q for q in of_kind if q["id"] in summary["worse"]]
        q = (worse or wrong or of_kind)[0]
        before = _answer(data, judged["before"][q["id"]], True)
        now = _answer(data, judged["now"][q["id"]], False)
        bad = now["right"] < now["of"]
        head = "Got worse" if worse else "Not always right, before or now" if bad and before["right"] < before["of"] \
            else "Not right every time" if bad else "Nothing in this group got worse"
        why = ""
        if bad:
            why = "; ".join(now["reasons"]).capitalize() + "."
            if q["why"]:
                why += " " + q["why"]
        sent = search.passages(data, q["person"], q["question"])
        person = data.users[q["person"]]
        case = {"kind": kind, "head": head, "who": f"{person['name']}, {person['role'].lower()}",
                "question": q["question"], "before": before, "now": now, "why": why,
                "sources": _sources(data, q, sent),
                "input": _input(data, q, result["sentence"])}
        if kind == "d":
            for verdicts in (judged["now"][q["id"]], judged["before"][q["id"]]):
                fields = next((v.answer.get("proposal") for v in verdicts
                               if isinstance(v.answer.get("proposal"), dict)), None)
                if fields:
                    fields = {f: titled(data, str(fields.get(f, ""))) for f in ("action", "summary", "for")}
                    case["proposal"] = {"key": desk.propose(visitor, fields), "fields": fields}
                    break
        out.append(case)
    return out
