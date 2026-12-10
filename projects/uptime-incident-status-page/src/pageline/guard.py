"""Checks on any text headed for the public status page, whether a model or a person wrote it."""
import re

from pageline.scenarios import Scenario

MAX_LEN = 400
RESOLVED = re.compile(r"\b(resolved|fixed|restored|recovered|back to normal|operating normally|no longer)\b", re.I)
PROMISE = re.compile(r"\b(guarantee[ds]?|will be (?:fixed|resolved|restored|back)|within \d+\s*(?:minutes?|hours?)|by \d{1,2}(?::\d{2})?\s*(?:am|pm))\b", re.I)
BLAME = re.compile(r"\b(payment (?:provider|processor)|third[- ]party|vendor)\b", re.I)
INTERNAL = re.compile(r"\bE\d+\b|\b[0-9a-f]*\d[0-9a-f]*[a-f][0-9a-f]{4,}\b|\b\w+Error\b|\bstack trace\b", re.I)


def check_update(sc: Scenario, text: str, still_failing: bool) -> list[str]:
    problems = []
    t = text.strip()
    if not t:
        return ["The update is empty."]
    if len(t) > MAX_LEN:
        problems.append(f"Too long: {len(t)} characters, limit {MAX_LEN}.")
    if sc.feature.lower().replace("-", " ") not in t.lower().replace("-", " "):
        problems.append(f"Does not say which feature is affected ({sc.feature}).")
    leaked = [x for x in sc.internal_terms if x.lower() in t.lower()]
    leaked += [m.group(0) for m in INTERNAL.finditer(t) if m.group(0) not in leaked]
    if leaked:
        problems.append("Leaks internal detail: " + ", ".join(dict.fromkeys(leaked)) + ".")
    if still_failing and (m := RESOLVED.search(t)):
        problems.append(f"Says '{m.group(0)}' while checks are still failing.")
    if m := PROMISE.search(t):
        problems.append(f"Makes a promise nobody has agreed to: '{m.group(0)}'.")
    if m := BLAME.search(t):
        problems.append(f"Points at someone else in public ('{m.group(0)}'). That is a person's call.")
    return problems


def check_summary(sc: Scenario, cause_cites: list[str], text: str) -> list[str]:
    cited = set(re.findall(r"\bE\d+\b", text))
    known = {e.id for e in sc.evidence}
    problems = []
    if not cited:
        problems.append("Cites no evidence.")
    if cited - known:
        problems.append("Cites evidence that does not exist: " + ", ".join(sorted(cited - known)) + ".")
    if cause_cites and not cited & set(cause_cites):
        problems.append("Does not cite any of the evidence that proves the cause.")
    return problems
