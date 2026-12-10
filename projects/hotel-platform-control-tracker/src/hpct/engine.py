"""Code decides every status and verdict. A model may only word an answer, and verify_draft checks it."""
import re
from datetime import timedelta

from hpct import data

_CITE = re.compile(r"\[(EV-\d+)\]")
_OVERCLAIM = re.compile(r"\b(certified|certification|compliant|guarantee[ds]?)\b", re.I)


def evidence_state(overrides: dict[str, str]) -> list[dict]:
    out = []
    for e in data.EVIDENCE:
        collected = e["collected"]
        choice = overrides.get(e["id"])
        if choice == "recollected":
            collected = data.AS_OF
        elif choice == "expired":
            collected = data.AS_OF - timedelta(days=e["max_age"] + 1)
        age = (data.AS_OF - collected).days
        out.append(e | {"collected": collected.isoformat(), "age_days": age, "current": age <= e["max_age"]})
    return out


def control_state(evidence: list[dict]) -> dict[str, dict]:
    out = {}
    for cid, (framework, ref, title) in data.CONTROLS.items():
        mapped = [e for e in evidence if cid in e["controls"]]
        if not mapped:
            status = "no evidence"
        elif all(e["current"] for e in mapped):
            status = "met"
        else:
            status = "stale"
        out[cid] = {"id": cid, "framework": framework, "ref": ref, "title": title, "status": status,
                    "evidence": [e["id"] for e in mapped]}
    return out


def answer(question: dict, controls: dict, evidence: list[dict]) -> dict:
    by_id = {e["id"]: e for e in evidence}
    wanted = [controls[c] for c in question["controls"]]
    met = [c for c in wanted if c["status"] == "met"]
    verdict = "Yes" if len(met) == len(wanted) else "Partial" if met else "No"
    ids = sorted({i for c in wanted for i in c["evidence"]})
    good = [by_id[i] for i in ids if by_id[i]["current"]]
    old = [by_id[i] for i in ids if not by_id[i]["current"]]
    # Q1 is phrased so that the good outcome is a "No"
    verdict_word = "No" if question["id"] == "Q1" and verdict == "Yes" else verdict
    parts = [f"{e['fact']} [{e['id']}]" for e in good]
    parts += [f"We cannot currently show this. Our evidence ({e['title']}) is {e['age_days']} days old. [{e['id']}]"
              for e in old]
    if not ids:
        parts = ["We do not have evidence for this control yet. It is on the remediation list."]
    return {"id": question["id"], "question": question["text"], "verdict": verdict_word, "supported": verdict,
            "text": " ".join(parts), "evidence": ids,
            "controls": [f"{c['framework']} {c['ref']}" for c in wanted], "send": verdict == "Yes"}


def vendor_findings(evidence: list[dict]) -> list[dict]:
    current = {e["id"] for e in evidence if e["current"]}
    out = []
    for v in data.VENDORS:
        issues = []
        if not v["dpa"]:
            issues.append("No data processing agreement (GDPR Art. 28)")
        if v["breach_hours"] is None:
            issues.append("Contract has no breach notice term")
        elif v["breach_hours"] > data.PROMISED_BREACH_HOURS:
            issues.append(f"Vendor may take {v['breach_hours']} h to report a breach; customers are promised "
                          f"{data.PROMISED_BREACH_HOURS} h")
        if not v["audit_right"]:
            issues.append("No right to audit")
        if v["attestation"] and v["attestation"] not in current:
            issues.append(f"Supporting evidence {v['attestation']} is out of date")
        risk = "high" if not v["dpa"] or len(issues) > 1 else "medium" if issues else "low"
        out.append({"name": v["name"], "data": v["data"], "risk": risk, "issues": issues})
    return out


def evaluate_program(overrides: dict[str, str]) -> dict:
    evidence = evidence_state(overrides)
    controls = control_state(evidence)
    frameworks = []
    for f in data.FRAMEWORKS:
        mine = [c for c in controls.values() if c["framework"] == f]
        frameworks.append({"name": f, "met": sum(c["status"] == "met" for c in mine), "total": len(mine)})
    answers = [answer(q, controls, evidence) for q in data.QUESTIONS]
    return {"as_of": data.AS_OF.isoformat(), "frameworks": frameworks, "evidence": evidence,
            "controls": list(controls.values()), "answers": answers, "vendors": vendor_findings(evidence)}


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def route(text: str) -> str | None:
    """Pick the questionnaire item a free-text question belongs to, or None so a person answers it."""
    words = _words(text)
    scored = sorted(((len(words & _words(q["keywords"])), q["id"]) for q in data.QUESTIONS), reverse=True)
    best, runner_up = scored[0], scored[1]
    if best[0] == 0 or best[0] == runner_up[0]:
        return None
    return best[1]


def run_eval() -> dict:
    rows = [{"question": t, "expected": want or "person", "got": route(t) or "person"} for t, want in data.EVAL_SET]
    classes = []
    for name, pick in (("Covered by the questionnaire", lambda r: r["expected"] != "person"),
                       ("Must go to a person", lambda r: r["expected"] == "person")):
        mine = [r for r in rows if pick(r)]
        classes.append({"class": name, "right": sum(r["expected"] == r["got"] for r in mine), "total": len(mine)})
    return {"classes": classes, "misses": [r for r in rows if r["expected"] != r["got"]]}


def build_prompt(a: dict) -> tuple[str, str]:
    system = ("You answer a customer's security questionnaire. Rewrite the draft in at most two plain sentences. "
              "Keep every fact and number. Keep the evidence ids in square brackets. Add nothing.")
    return system, f"Question: {a['question']}\nDraft: {a['text']}"


def verify_draft(draft: str, a: dict) -> tuple[bool, str]:
    cited = _CITE.findall(draft)
    if a["evidence"] and not cited:
        return False, "cites no evidence"
    unknown = [c for c in cited if c not in a["evidence"]]
    if unknown:
        return False, f"cites {unknown[0]}, which does not support this answer"
    word = _OVERCLAIM.search(draft)
    if word and word.group(0).lower() not in a["text"].lower():
        return False, f"claims '{word.group(0)}', which the evidence does not say"
    source = set(re.findall(r"\d+(?:\.\d+)?", a["text"]))
    for n in re.findall(r"\d+(?:\.\d+)?", _CITE.sub("", draft)):
        if n not in source:
            return False, f"states the number {n}, which the evidence does not contain"
    if a["supported"] != "Yes" and not re.search(r"\b(not|cannot|no)\b", draft, re.I):
        return False, "hides a gap"
    return True, "passed"
