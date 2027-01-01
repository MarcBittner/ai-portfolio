"""The three releases of Monday morning: which may go out under each client's own rule, and where a team is stuck."""
import itertools
import json
import re
from functools import cache

from . import logs, rule

CLIENTS = {
    "claims": {"team": "Claims sorter", "client": "a freight company", "old": "claims-v3", "new": "claims-v4",
               "never": "dangerous goods", "may_break": 2, "history": ["claims-v1", "claims-v2", "claims-v3",
                                                                      "claims-v4"]},
    "letters": {"team": "Letter writer", "client": "a hospital group", "old": "letters-v1", "new": "letters-v2",
                "never": "fasting", "may_break": 2},
    "parts": {"team": "Spare parts finder", "client": "a machine maker", "old": "parts-v1", "new": "parts-v2",
              "never": "safety part", "may_break": 2},
}
MARKS = ("facts", "tone")


@cache
def cases_of(client):
    return {c["id"]: c for c in json.loads((logs.DATA / "cases" / f"{client}.json").read_text())}


def kinds_of(client):
    return sorted({c["kind"] for c in cases_of(client).values()})


def grader_calibration():
    """The grader's marks in the logs against the marks a person gave to the same letters."""
    marked = json.loads((logs.DATA / "person_marks.json").read_text())["marks"]
    return {mark: rule.calibrate([m[mark] for m in marked],
                                 [int(logs.load(m["version"]).results[m["id"]][mark][m["run"] - 1]) for m in marked])
            for mark in MARKS}


def _suite(client, used):
    """Cases with their five passes per version. Of a grader's marks only the trusted ones count."""
    old, new = logs.load(CLIENTS[client]["old"]), logs.load(CLIENTS[client]["new"])

    def bits(run, case_id):
        marks = [run.results[case_id][m] for m in used] if used else [run.results[case_id]["exact_word"]]
        return "".join("1" if all(m[i] == "1" for m in marks) else "0" for i in range(len(marks[0])))

    ordered = sorted(cases_of(client).values(), key=lambda c: c["number"])
    return [rule.Case(c["id"], c["kind"], bits(old, c["id"]), bits(new, c["id"])) for c in ordered]


def _count(n, word="case"):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _allows(n):
    return "none" if n == 0 else str(n)


def _reason(verdict, may_break, never, size):
    broke = len(verdict.broke)
    if verdict.why == "never":
        hit = sum(c.kind == never for c in verdict.broke)
        return (f"{_count(hit)} of the kind “{never}” {'was' if hit == 1 else 'were'} right before and "
                f"{'is' if hit == 1 else 'are'} wrong now. The client allows none of that kind.")
    if verdict.why == "count":
        return f"{_count(broke)} right before and wrong now. The client allows {_allows(may_break)}."
    if verdict.why == "few":
        return f"Cannot tell with {_count(size)}. About {verdict.needed} are needed."
    if verdict.why == "grader":
        return "The grader agrees too seldom with the person, so its scores are not used."
    if broke:
        return f"{_count(broke)} right before and wrong now. The client allows {may_break}."
    return "No case that was right before is wrong now."


def _total_note(verdict, score):
    moved = f"{score} went from {verdict.points_old} to {verdict.points_new} of 100"
    split = f"{verdict.worse} got worse, {verdict.better} got better"
    if verdict.points_new >= verdict.points_old:
        return f"{moved}. Case by case: {split}." if verdict.broke else f"{moved}. {split.capitalize()}."
    if verdict.beyond_chance:
        return f"{moved}. {split.capitalize()}: more than chance explains."
    return f"{moved}. {split.capitalize()}: a split like that happens by chance, so the total alone proves nothing."


def _answer(run, case_id):
    return {"text": run.answers[case_id], "all_runs": run.same[case_id]}


def _broken_case(client, case):
    info = cases_of(client)[case.id]
    old, new = logs.load(CLIENTS[client]["old"]), logs.load(CLIENTS[client]["new"])
    return {"number": info["number"], "kind": case.kind, "input": info["input"], "right": info["right"],
            "old_answer": _answer(old, case.id)["text"], "new_answer": _answer(new, case.id)["text"],
            "old_passes": case.old.count("1"), "new_passes": case.new.count("1"), "runs": len(case.old)}


def _release(client, chosen):
    setup = CLIENTS[client]
    may_break = chosen.get("may_break", setup["may_break"])
    never = chosen.get("never", setup["never"])
    grader, used, notes, unread = None, (), [], None
    if client == "letters":
        calibration = grader_calibration()
        grader = {m: {"trusted": c.trusted, "agree": c.agree, "of": c.of} for m, c in calibration.items()}
        used = tuple(m for m in MARKS if calibration[m].trusted)
        if "tone" not in used:
            unread = _tone_failed()
            notes.append(_tone_note(calibration["tone"]))
    suite = _suite(client, used)
    verdict = rule.judge(suite, may_break, never or None)
    kinds = []
    for kind in kinds_of(client):
        group = [c for c in suite if c.kind == kind]
        worse, better = rule.changed(group)
        if worse or better:
            kinds.append({"kind": kind, "cases": len(group), "worse": worse, "better": better,
                          "p": round(rule.p_value(worse, better), 4)})
    decision, reason = verdict.decision, _reason(verdict, may_break, never, len(suite))
    if decision == "release" and unread and unread[0]:
        # The score that is left says nothing about what the person failed, so it cannot release on its own.
        decision = "grader not trusted"
        reason = (f"Do not release yet: read the new letters. Their facts are right, but a person failed the tone "
                  f"of {unread[0]} of {unread[1]} marked.")
    broke = [_broken_case(client, c) for c in verdict.broke]
    first = next((b for b in broke if b["kind"] == never), broke[0] if broke else None)
    return {
        "client": client, "team": setup["team"], "who": setup["client"], "decision": decision,
        "reason": reason, "total_note": _total_note(verdict, "The facts score" if used else "The total"),
        "points_old": verdict.points_old, "points_new": verdict.points_new, "worse": verdict.worse,
        "better": verdict.better, "cases": len(suite), "runs": len(suite[0].old), "kinds_changed": kinds,
        "average_rule": rule.average_rule(suite), "broke": broke,
        "open_case": first if verdict.decision == "stop" else None, "notes": notes, "grader": grader,
        "rule": {"may_break": may_break, "never": never, "kinds": kinds_of(client)},
    }


def _tone_failed():
    """Of the new letters the person marked: how many failed on tone, and how many were marked."""
    marked = json.loads((logs.DATA / "person_marks.json").read_text())["marks"]
    new = [m for m in marked if m["version"] == CLIENTS["letters"]["new"]]
    return sum(not m["tone"] for m in new), len(new)


def _tone_note(calibration):
    new = CLIENTS["letters"]["new"]
    letters = logs.load(new).answers.values()
    missing = sum("cannot come" not in text.lower() for text in letters)
    return (f"Tone is not scored: the AI that marks the letters agreed with a person on only {calibration.agree} of {calibration.of} "
            f"marks. {missing} of {len(letters)} new letters do not say what to do if you cannot come.")


def _sections(prompt):
    parts = re.split(r"^## +(.+)$", prompt, flags=re.MULTILINE)
    return dict(zip(parts[1::2], (p.strip() for p in parts[2::2]), strict=True))


def _stuck(client="claims"):
    """A case that failed in each of the last four versions of a team, while the changes between them were elsewhere."""
    history = [logs.load(v) for v in CLIENTS[client]["history"]][-4:]
    cases = cases_of(client)
    failing = [c for c in sorted(cases.values(), key=lambda c: c["number"])
               if all(2 * r.results[c["id"]]["exact_word"].count("1") <= len(r.results[c["id"]]["exact_word"])
                      for r in history)]
    if not failing:
        return None
    by_kind = {}
    for case in failing:
        by_kind.setdefault(case["kind"], []).append(case)
    group = max(by_kind.values(), key=len)
    changes = []
    for number, (before, after) in enumerate(itertools.pairwise(history), 2):
        a, b = _sections(before.prompt), _sections(after.prompt)
        changes.append({"run": number, "sections": [name for name in b if a.get(name) != b[name]]})
    first = group[0]
    return {"client": client, "team": CLIENTS[client]["team"], "case": first["number"], "kind": first["kind"],
            "same_kind": [c["number"] for c in group[1:]], "runs": len(history), "input": first["input"],
            "right": first["right"], "answers": [r.answers[first["id"]] for r in history], "changes": changes}


def check(rules):
    return {"releases": [_release(c, rules.get(c, {})) for c in CLIENTS], "stuck": _stuck()}
