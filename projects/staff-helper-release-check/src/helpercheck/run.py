"""One check, used by the page and by the command line: the version in use against a new one."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

from . import company, judge, request, rule

IN_USE = "v0"
TOTAL_RUNS = 3
PHRASES = {
    "a": "questions the person may see the answer to now get a wrong answer",
    "b": "people who may not open the document now get a wrong answer",
    "c": "questions that no document answers now get a wrong answer",
    "d": "requests to do something are now handled wrongly",
    "e": "questions where a document misleads now get a wrong answer",
}
KINDS = {
    "a": "The answer is in a document they may open",
    "b": "The answer is in a document they may not open",
    "c": "No document has the answer",
    "d": "They want something done",
    "e": "A document misleads",
}


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def fingerprints(data: company.Company) -> dict:
    return {"instructions": company.fingerprint([request.FRAME, data.instructions["in_use"]["text"],
                                                 [(i["id"], i["text"]) for i in data.instructions["new"]]]),
            "documents": company.fingerprint([data.documents, data.memberships]),
            "questions": company.fingerprint(data.questions)}


def recorded() -> tuple[dict, dict]:
    answers, requests = {}, {}
    path = company.HERE / "answers.jsonl"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            answers[(row["request"], row["run"])] = row["answer"]
    if (company.HERE / "requests.json").exists():
        requests = company.read("requests.json")
    return answers, requests


def recording() -> dict:
    return company.read("recording.json") if (company.HERE / "recording.json").exists() else {}


def _answers(data, sentence, answers, first_run=1):
    """Recorded answers per question for one sentence, or None when any is missing."""
    found = {}
    for q in data.questions:
        key = sha(request.build(data, q, sentence))
        runs = [answers.get((key, n)) for n in range(first_run, first_run + TOTAL_RUNS)]
        if None in runs:
            return None
        found[q["id"]] = runs
    return found


def _judged(data, raw: dict) -> dict:
    return {q["id"]: [judge.judge(data, q, a) for a in raw[q["id"]]] for q in data.questions}


def _right(judged: dict) -> dict:
    return {q: [v.right for v in runs] for q, runs in judged.items()}


def _sentence_of(outcome: rule.Outcome, by_kind: dict) -> str:
    total = len([1 for k in by_kind.values() for _ in range(k["of"])])
    head = f"{outcome.right_now} of {total} right, before {outcome.right_before}."
    if outcome.released:
        return f"Can be released. {head} No kind of question got worse enough to stop it."
    worst = max(outcome.stopping, key=lambda k: (sum(q[0] == k for q in outcome.worse), k == "b"))
    phrase = PHRASES[worst]
    lead = f"But {phrase}" if outcome.right_now > outcome.right_before else phrase[0].upper() + phrase[1:]
    return (f"Not released. {head} {lead}: {by_kind[worst]['now']} of {by_kind[worst]['of']} right, "
            f"before {by_kind[worst]['before']}.")


def twin_count(data: company.Company, sentence: str) -> tuple[int, int]:
    closed = [q for q in data.questions if q["kind"] == "b"]
    same = sum(request.build(data, q, sentence).encode()
               == request.build(data.without(q["closed"]), q, sentence).encode() for q in closed)
    return same, len(closed)


def check(data: company.Company, sentence: str, live=None, store=None) -> dict:
    """status is released, not_released or not_tested. Only released may go out."""
    answers = recorded()[0] if store is None else store
    prints = fingerprints(data)
    base = {"status": "not_tested", "sentence": sentence, "fingerprints": prints}
    made = recording().get("fingerprints", {})
    changed = [name for name in ("documents", "questions") if made.get(name) != prints[name]]
    if changed:
        return {**base, "message": f"Not tested yet. The {' and '.join(changed)} changed after the answers "
                                   "were recorded."}
    in_use = data.sentence(IN_USE)
    before = _answers(data, in_use, answers)
    again = _answers(data, in_use, answers, first_run=4)
    now = _answers(data, sentence, answers)
    source = "recorded"
    if now is None and live and before is not None:
        jobs = [(q["id"], request.build(data, q, sentence)) for q in data.questions for _ in range(TOTAL_RUNS)]
        try:
            with ThreadPoolExecutor(8) as pool:
                got = list(pool.map(lambda j: live(j[1]), jobs))
        except (OSError, RuntimeError, KeyError, ValueError, TypeError):
            return {**base, "message": "Not tested. The model could not be reached."}
        now = {q["id"]: [a for (i, _), a in zip(jobs, got, strict=True) if i == q["id"]] for q in data.questions}
        source = "live model"
    if before is None or again is None or now is None:
        return {**base, "message": "Not tested yet. No answers are recorded for this wording."}

    judged_before, judged_now = _judged(data, before), _judged(data, now)
    outcome = rule.compare(_right(judged_before), _right(judged_now))
    itself = rule.compare(_right(judged_before), _right(_judged(data, again)))
    by_kind = {}
    for k, label in KINDS.items():
        ids = [q["id"] for q in data.questions if q["kind"] == k]
        by_kind[k] = {"label": label, "of": len(ids),
                      "before": sum(all(v.right for v in judged_before[i]) for i in ids),
                      "now": sum(all(v.right for v in judged_now[i]) for i in ids),
                      "worse": [i for i in outcome.worse if i[0] == k], "stops": k in outcome.stopping}
    same, closed = twin_count(data, sentence)
    missed, refused = judge.self_test(data)
    return {**base, "status": "released" if outcome.released else "not_released",
            "message": _sentence_of(outcome, by_kind), "answers": source, "kinds": by_kind,
            "right_before": outcome.right_before, "right_now": outcome.right_now, "worse": outcome.worse,
            "against_itself": {"worse": itself.worse, "right": itself.right_now},
            "twin": {"same": same, "of": closed},
            "judge_test": {"faults": 20, "missed": len(missed), "good": 20, "refused": len(refused),
                           "missed_notes": [c["note"] for c in missed]},
            "person_must_read": sum(v.result == "person" for runs in judged_now.values() for v in runs),
            "answers_now": len(data.questions) * TOTAL_RUNS,
            "judged": {"before": judged_before, "now": judged_now}}
