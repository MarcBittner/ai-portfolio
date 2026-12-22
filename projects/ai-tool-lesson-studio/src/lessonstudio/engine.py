import re

from .data import WORKFLOWS

ABSOLUTES = r"\b(always|never|guarantee[sd]?|perfect(?:ly)?|flawless(?:ly)?|every time|100 ?%|error[- ]free|any size|unlimited)(?!\w)"
UNMEASURED = r"\b(faster|saves?|saving|hours|minutes|cheaper|more accurate|best)\b"


def numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", text)}


def run_check(check: dict, source: str, output: str) -> tuple[bool, str]:
    low = output.lower()
    kind = check["kind"]
    if kind == "has":
        ok = any(w.lower() in low for w in check["any"])
        return ok, "found" if ok else "missing: " + " / ".join(check["any"])
    if kind == "lacks":
        hit = [w for w in check["any"] if w.lower() in low]
        return not hit, f"output says '{hit[0]}'" if hit else "not present"
    if kind == "max_words":
        n = len(output.split())
        return n <= check["n"], f"{n} words"
    # list markers are not claims
    body = re.sub(r"(?m)^\s*\d+[.)]\s", "", output)
    extra = sorted(numbers(body) - numbers(source))
    return not extra, "new number: " + ", ".join(extra) if extra else "no new numbers"


def score(workflow: str, outputs: dict[str, str]) -> list[dict]:
    results = []
    for case in WORKFLOWS[workflow]["cases"]:
        output = (outputs.get(case["id"]) or "").strip()
        if not output:
            continue
        checks = []
        for c in case["checks"]:
            ok, why = run_check(c, case["input"], output)
            checks.append({"name": c["name"], "topic": c["topic"], "ok": ok, "why": why})
        results.append({"id": case["id"], "label": case["label"], "output": output, "checks": checks, "ok": all(c["ok"] for c in checks)})
    return results


def package(workflow: str, tool: str, results: list[dict], source: str) -> dict:
    """Lesson, newsletter item and video script, written from the test record and nothing else."""
    wf = WORKFLOWS[workflow]
    total_cases = len(wf["cases"])
    checks = [c for r in results for c in r["checks"]]
    passed = sum(c["ok"] for c in checks)
    works = [f"{r['label']}: passed all {len(r['checks'])} checks" for r in results if r["ok"]]
    fails = [f"{r['label']}: {c['name']} - {c['why']}" for r in results for c in r["checks"] if not c["ok"]]
    scope = f"Tested {tool} on {len(results)} of {total_cases} inputs; {passed} of {len(checks)} checks passed ({source})."
    limits = fails or ["No check failed on these inputs. That is not proof it cannot fail on yours."]
    title = wf["title"]
    lesson = "\n".join(
        [f"# {title}", f"For {wf['audience']}. {scope}", "", "## You will be able to"]
        + [f"- {o}" for o in wf["objectives"]]
        + ["", "## Try it", f"1. Paste your input with this instruction: \"{wf['task']}\"", "2. Read the output against the source.", f"3. {wf['verify']}"]
        + ["", "## What worked"] + [f"- {w}" for w in works or ["Nothing passed every check."]]
        + ["", "## Where it broke"] + [f"- {f}" for f in limits]
        + ["", "## How to judge your own result", f"- {wf['verify']}", "- Retest when the tool or model changes."]
    )
    headline = f"We tested {tool} on a real job: {title.lower()}"
    news = "\n".join([headline, "", scope, f"Watch for: {limits[0]}", f"Before you use it: {wf['verify']}"])
    video = "\n".join(
        [
            f"[0:00 on camera] Can {tool} {title[0].lower() + title[1:]}? I tested it.",
            f"[0:10 screen] Show the instruction: {wf['task']}",
            f"[0:25 screen] {works[0] if works else 'No input passed every check.'}",
            f"[0:40 screen] {limits[0]}",
            f"[0:52 on camera] {wf['verify']}",
        ]
    )
    return {"scope": scope, "lesson": lesson, "newsletter": news, "video": video}


def check_draft(draft: str, results: list[dict], scope: str) -> list[dict]:
    """Flags sentences the test record cannot support. A clean sentence is unflagged, not proven."""
    known = numbers(scope) | numbers(" ".join(r["label"] + " " + " ".join(c["name"] + " " + c["why"] for c in r["checks"]) for r in results))
    failed = {c["topic"] for r in results for c in r["checks"] if not c["ok"]}
    out = []
    for s in (s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", draft)):
        if not s:
            continue
        flags = []
        m = re.search(ABSOLUTES, s, re.I)
        if m:
            flags.append(f"'{m.group(0)}' is more than {len(results)} test inputs can show")
        extra = sorted(numbers(s) - known)
        if extra:
            flags.append("number not in the test record: " + ", ".join(extra))
        m = re.search(UNMEASURED, s, re.I)
        if m:
            flags.append(f"'{m.group(0)}': speed, cost and ranking were not measured")
        if re.search(r"\b(handles|gets .* right|keeps|reliably|accurately)\b", s, re.I):
            for topic in sorted(failed):
                if topic.rstrip("s") in s.lower():
                    flags.append(f"a test on {topic} failed")
        out.append({"sentence": s, "flags": flags})
    return out
