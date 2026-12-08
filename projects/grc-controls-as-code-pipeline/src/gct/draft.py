import re

from gct.engine import BY_ID, retrieve

FIX_SYSTEM = ("You help a GRC engineer. Reply with exactly two short sentences and nothing else. "
              "Sentence 1 says what failed on which resource and cites the test id in square brackets. "
              "Sentence 2 says which team should fix it and by when. Do not repeat the input. "
              "Example: Encryption is off on export-staging [T01]. Platform should enable it within 30 days.")
Q_SYSTEM = ("You answer a customer's security question for a compliance team. Use only the facts given. "
            "Reply with exactly two short sentences, cite test ids in square brackets, and state any failure plainly. "
            "Never use the words all, every, fully or always.")
LABELS = ("Test [", "Facts:", "Question:", "Owner:", "Failed:")
OVERSTATE = ("all", "every", "fully", "always")
AUTH_WORDS = ("authorized", "authorised", "authorization", "certified", "certification", "attest")


def fix_prompt(f: dict) -> tuple[str, str]:
    return FIX_SYSTEM, (f"Test [{f['test']}]: {f['title']}. Failed: resource {f['resource']}, {f['required']}, "
                        f"observed {f['observed']}. Owner: {f['owner']}, due in {f['due_days']} days.\nYour two sentences:")


def facts(run: dict, test_ids: list[str]) -> list[str]:
    out = []
    for tid in test_ids:
        rows = [r for r in run["results"] if r["test"] == tid]
        if not rows:
            continue
        bad = [r["resource"] for r in rows if not r["ok"]]
        line = f"[{tid}] {BY_ID[tid]['title']}: {len(rows) - len(bad)} of {len(rows)} pass"
        out.append(line + (f"; failing: {', '.join(bad)}" if bad else ""))
    return out


def question_plan(run: dict, question: str) -> dict:
    """What the system can say before any model is involved: matched tests, facts, and a plain answer."""
    low = question.lower()
    if any(w in low for w in AUTH_WORDS):
        return {"kind": "authorization", "tests": [], "facts": [],
                "answer": "This demo's test evidence cannot establish a certification or authorization, so none is claimed. "
                          "Route the question to the compliance owner with the audit report."}
    tests = retrieve(question, run["profile"])
    fx = facts(run, tests)
    if not fx:
        return {"kind": "no-evidence", "tests": [], "facts": [],
                "answer": "No automated test covers this question. Route it to a human owner and attach policy evidence."}
    return {"kind": "evidence", "tests": tests, "facts": fx, "answer": " ".join(fx) + "."}


def question_prompt(plan: dict, question: str) -> tuple[str, str]:
    return Q_SYSTEM, f"Question: {question}\nFacts:\n" + "\n".join(plan["facts"]) + "\nYour two sentences:"


def _verify_common(text: str, context: str, known: set[str]) -> tuple[bool, str]:
    if any(label in text for label in LABELS):
        return False, "repeats the input instead of drafting"
    for num in re.findall(r"\d+", text):
        if num not in context:
            return False, f"figure {num} is not in the facts"
    cited = set(re.findall(r"\[(T\d{2})\]", text))
    if not cited:
        return False, "cites no test id"
    if cited - known:
        return False, f"cites {sorted(cited - known)[0]}, which is not in the facts"
    if len(text.split()) > 80:
        return False, "too long"
    return True, ""


def verify_fix(text: str, f: dict) -> tuple[bool, str]:
    ok, why = _verify_common(text, fix_prompt(f)[1], {f["test"]})
    if not ok:
        return False, why
    if f["resource"] not in text:
        return False, f"does not name {f['resource']}"
    return True, "cites the test, names the resource; every figure is in the finding"


def verify_answer(text: str, plan: dict) -> tuple[bool, str]:
    context = " ".join(plan["facts"])
    ok, why = _verify_common(text, context, set(plan["tests"]))
    if not ok:
        return False, why
    toks = set(re.findall(r"[a-z]+", text.lower()))
    if toks & set(OVERSTATE):
        return False, "overstates (uses all/every/fully/always)"
    if any("failing" in x for x in plan["facts"]) and not toks & {"fail", "fails", "failing", "failed", "not", "gap", "gaps"}:
        return False, "leaves out a failing result"
    return True, "cites only tests in the facts; figures match; no overstatement; failures stated"

