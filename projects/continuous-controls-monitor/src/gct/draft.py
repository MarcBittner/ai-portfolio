import re

from gct.engine import BY_ID, retrieve

FIX_SYSTEM = ("Write a note for an engineer in exactly two short sentences, in this form: "
              "'<resource> failed test <test id> because <what is wrong>. <Owner> should fix it within <N> days.' "
              "Use only the facts given.")
Q_SYSTEM = ("Answer a customer's security question in exactly two short sentences. Begin with the given verdict word and a colon, "
            "then give the reason, then say plainly what fails, or that nothing fails. "
            "Use only the facts given. Never use the words all, every, fully or always.")
LABELS = ("Facts:", "Question:", "Note:", "Answer:", "Verdict:")
OVERSTATE = ("all", "every", "fully", "always")
AUTH_WORDS = ("authorized", "authorised", "authorization", "certified", "certification", "attest")


def fix_prompt(f: dict) -> tuple[str, str]:
    return FIX_SYSTEM, (f"Facts: test id {f['test']}; resource {f['resource']}; problem: {f['title']} fails "
                        f"({f['required']}, observed {f['observed']}); owner {f['owner']}; due in {f['due_days']} days.\nNote:")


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


def verdict(run: dict, test_ids: list[str]) -> str:
    rows = [r for r in run["results"] if r["test"] in test_ids]
    bad = sum(not r["ok"] for r in rows)
    return "Yes" if bad == 0 else "No" if bad == len(rows) else "Partly"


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
    return {"kind": "evidence", "tests": tests, "facts": fx, "verdict": verdict(run, tests), "answer": " ".join(fx) + "."}


def question_prompt(plan: dict, question: str) -> tuple[str, str]:
    return Q_SYSTEM, f"Question: {question}\nFacts:\n" + "\n".join(plan["facts"]) + f"\nVerdict: {plan['verdict']}\nAnswer:"


def _verify_common(text: str, context: str, known: set[str]) -> tuple[bool, str]:
    if any(label in text for label in LABELS):
        return False, "repeats the input instead of drafting"
    for num in re.findall(r"\d+", text):
        if num not in context:
            return False, f"figure {num} is not in the facts"
    cited = set(re.findall(r"\bT\d{2}\b", text))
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
    return True, "names the resource; no other test id; every figure is in the finding"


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
    lead = re.match(r"\W*(yes|no|partly)\b", text, re.I)
    if lead and lead.group(1).lower() != plan["verdict"].lower():
        return False, f"opens with {lead.group(1)} but the computed verdict is {plan['verdict']}"
    return True, f"consistent with the computed verdict ({plan['verdict']}); no test id outside the facts; figures match; failures stated"

