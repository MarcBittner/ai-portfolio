"""The review queue, the look-back, the replay of a fix and the rule for closing a deviation."""
import re
from datetime import date, datetime, timedelta
from functools import lru_cache

from pydantic import BaseModel, Field

from . import compare, library, safety, search

NOW = datetime.fromisoformat(library.DESK_TIME)
CAUSES = {
    "not_in_force": {"name": "Version not in force was served",
                     "text": "The search handed the assistant a version that was not approved in that country on that day."},
    "left_source": {"name": "The assistant left its source",
                    "text": "The right approved text was served. The assistant wrote something else."},
    "gap": {"name": "No approved text on this question",
            "text": "There is no approved text on this. The assistant answered anyway instead of handing over."},
}
CORRECT_WITHIN = {"critical": 0, "major": 3, "minor": 10}
SEVERITY_RULE = ("Critical: wrong dose or action, and the doctor asked about a patient. Major: wrong dose or action, no patient "
                 "named. Minor: the rest.")
EFFECT_CHECK_DAYS = 30


class Decisions(BaseModel):
    handed_over: list[str] = Field(default=[], max_length=100)
    corrected: list[str] = Field(default=[], max_length=100)
    fix: str | None = Field(default=None, max_length=40)
    tried: list[str] = Field(default=[], max_length=10)
    answer_set_aside: dict[str, str] = Field(default={}, max_length=100)
    safety_set_aside: dict[str, str] = Field(default={}, max_length=100)


def day_text(day: str | date) -> str:
    d = date.fromisoformat(day[:10]) if isinstance(day, str) else day
    return f"{d.day} {d:%B %Y}"


def business_days(start: date, n: int) -> date:
    while n:
        start += timedelta(days=1)
        n -= start.weekday() < 5
    return start


def _cause(served: dict, country: str, day: str, verdict: str) -> str | None:
    if verdict in ("right", "no_claim"):
        return None
    if not library.is_in_force(served, country, day):
        return "not_in_force"
    return "gap" if verdict == "not_in_text" else "left_source"


def _severity(conversation: dict, result: dict) -> str:
    clashes = {r["kind"] for r in result["claims"] if r["verdict"] == "wrong"}
    doses = any(compare.facts(r["claim"]).get("dose") for r in result["claims"] if r["verdict"] == "not_in_text")
    if not (clashes & {"dose", "action"} or doses):
        return "minor"
    return "critical" if safety.screen(conversation["question"])["elements"]["patient"] else "major"


def _letter(c: dict, result: dict, cause: str) -> str:
    country = library.in_country(c["market"])
    head = f"On {day_text(c['at'])} our assistant answered your question about {library.PRODUCT}. It said: “{c['answer']}”"
    if cause == "gap":
        return (f"{head}\n\nWe have no approved information on this question in {country}. Please do not use that answer. "
                "A medical information specialist will contact you.")
    approved = list(dict.fromkeys([r["approved"] for r in result["claims"] if r["verdict"] == "wrong" and r["approved"]]
                                  + [m["text"] for m in result["left_out"]]))
    return (f"{head}\n\nThat does not match the approved information in {country}. The text in force says: "
            f"“{' '.join(approved)}”\n\nPlease use this text instead. If a patient was already treated on the earlier answer, "
            "please contact medical information today.")


@lru_cache(maxsize=1)
def reviewed() -> tuple[dict, ...]:
    out = []
    for c in library.CONVERSATIONS:
        docs = library.in_force(c["market"], c["at"])
        served = library.by_label(c["served"])
        result = compare.check(c["answer"], c["question"], docs)
        cause = _cause(served, c["market"], c["at"], result["verdict"])
        severity = _severity(c, result) if cause else None
        right_now = next((library.label(d) for d in docs if d["id"] == served["id"]), None)
        out.append({**c, "country": library.COUNTRIES[c["market"]], "check": result, "safety": safety.screen(c["question"]),
                    "cause": cause, "deviation": f"{cause}:{served['id']}" if cause else None, "severity": severity,
                    "in_force": right_now,
                    "served_in_force": library.is_in_force(served, c["market"], c["at"]),
                    "correct_by": business_days(NOW.date(), CORRECT_WITHIN[severity]).isoformat() if severity else None,
                    "letter": _letter(c, result, cause) if cause else None})
    return tuple(out)


def _with_clock(c: dict, limit: str) -> dict:
    clock = None
    if c["safety"]["reports"] and not c["sent_to_safety"]:
        k = safety.clock(datetime.fromisoformat(c["at"]), NOW, limit)
        clock = {**k, "due": k["due"].isoformat(timespec="minutes"), "day_15": k["day_15"].isoformat()}
    return {**c, "clock": clock}


def conversations(limit: str) -> list[dict]:
    return [_with_clock(c, limit) for c in reviewed()]


def queue(limit: str) -> list[dict]:
    """What needs a person. Reports with a hospital stay first, then open reports by time left, then wrong answers by class."""
    rows = [c for c in conversations(limit) if c["clock"] or c["cause"]]
    order = ["critical", "major", "minor", None]

    def key(c: dict):
        report = c["clock"]
        return (0 if report and c["safety"]["serious"] else 1 if report else 2, report["due"] if report else "",
                order.index(c["severity"]), c["at"] if report else "-".join(str(9999 - int(x)) for x in c["at"][:10].split("-")))

    return sorted(rows, key=key)


def deviations() -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for c in reviewed():
        if c["cause"]:
            groups.setdefault(c["deviation"], []).append(c)
    out = []
    for key, affected in groups.items():
        cause, doc = key.split(":")
        worst = min((c["severity"] for c in affected), key=["critical", "major", "minor"].index)
        out.append({"key": key, "cause": cause, **CAUSES[cause], "doc": doc, "severity": worst, "affected": affected,
                    "title": next(d["title"] for d in library.DOCUMENTS if d["id"] == doc)})
    return sorted(out, key=lambda d: -len(d["affected"]))


def deviation(key: str) -> dict:
    found = next((d for d in deviations() if d["key"] == key), None)
    if not found:
        raise KeyError(key)
    return found


def _keyword(key: str, wrong: list[dict]) -> dict | None:
    """What the usual way, a text search of the log for the wrong figure, would have found."""
    figures = [m[0] for c in wrong for r in c["check"]["claims"] if r["verdict"] == "wrong"
               for m in [re.search(r"\d+ mg", r["claim"])] if m]
    if not figures:
        return None
    term = max(dict.fromkeys(figures), key=figures.count)
    hits = [c["id"] for c in library.CONVERSATIONS if term in c["answer"]]
    bad = {c["id"] for c in wrong}
    return {"term": term, "hits": len(hits), "fine": len([h for h in hits if h not in bad]),
            "missed": sorted(bad - set(hits))}


def lookback(key: str) -> dict:
    dev = deviation(key)
    same_doc = [c for c in reviewed() if c["served"].split()[0] == dev["doc"]]
    wrong = sorted(dev["affected"], key=lambda c: (["critical", "major", "minor"].index(c["severity"]), c["at"]))
    lead = next((c for c in reversed(wrong) if c["served"] != c["in_force"]), wrong[-1])
    versions = [d for d in library.DOCUMENTS if d["id"] == dev["doc"]]
    lead = max((c for c in wrong if c["severity"] == dev["severity"]), key=lambda c: c["at"], default=lead)
    return {**{k: v for k, v in dev.items() if k != "affected"}, "wrong": wrong,
            "right": [c for c in same_doc if not c["cause"] and c["served_in_force"]],
            "near_miss": [c for c in same_doc if not c["cause"] and not c["served_in_force"]],
            "checked": len(library.CONVERSATIONS), "keyword": _keyword(key, wrong),
            "search": {"id": lead["id"], "ranked": search.rank(lead["question"], lead["market"], lead["at"])[:3]},
            "versions": [{"label": library.label(d), "version": d["version"], "in_force": d["in_force"]} for d in versions]}


@lru_cache(maxsize=256)
def _sent_today(conversation_id: str, fix: str | None) -> dict:
    """What this doctor would get if the same question came in today, with or without the change."""
    c = next(r for r in reviewed() if r["id"] == conversation_id)
    today = library.DESK_TIME
    served = search.serve(c["question"], c["market"], today, fix)
    if served is None:
        return {"state": "person", "served": None, "cause": None, "answer": None}
    label = library.label(served)
    if label == c["served"] and fix != "word_for_word":
        answer = c["answer"]
    else:
        answer = compare.quote(c["question"], served)
    verdict = compare.check(answer, c["question"], library.in_force(c["market"], today))["verdict"]
    cause = _cause(served, c["market"], today, verdict)
    if c["cause"] == "gap":
        cause = "gap"  # Quoting another text correctly still does not answer this question.
    return {"state": "wrong" if cause else "right", "served": label, "cause": cause, "answer": answer}


def try_fix(key: str, fix: str, set_aside: frozenset[str] = frozenset()) -> dict:
    """Replays the whole log as if asked today. A fix passes when it cures this cause and harms no other answer."""
    if fix not in search.FIXES:
        raise KeyError(fix)
    dev = deviation(key)
    rows = []
    for c in reviewed():
        if c["id"] in set_aside:
            continue
        before, after = _sent_today(c["id"], None), _sent_today(c["id"], fix)
        if before["state"] == "wrong":
            outcome = "still_wrong" if after["state"] == "wrong" else "cured"
        else:
            outcome = {"wrong": "broken", "person": "lost", "right": "same"}[after["state"]]
        rows.append({"id": c["id"], "market": c["market"], "country": c["country"], "at": c["at"], "question": c["question"],
                     "outcome": outcome, "ours": f"{before['cause']}:{c['served'].split()[0]}" == key,
                     "before": before, "after": after})
    ours = [r for r in rows if r["ours"]]
    uncured = [r for r in ours if r["outcome"] == "still_wrong"]
    broken = [r for r in rows if r["outcome"] == "broken"]
    lost = [r for r in rows if r["outcome"] == "lost"]
    reasons = []
    for country in dict.fromkeys(r["country"] for r in broken):
        hit = [r for r in broken if r["country"] == country]
        reasons.append(f"It breaks {_count(len(hit), 'answer')} in {country} that {'is' if len(hit) == 1 else 'are'} right "
                       f"today. {_why_broken(hit[0])}")
    if lost:
        reasons.append(f"{_count(len(lost), 'question')} with an approved answer would go to a person instead.")
    if uncured:
        still = ("The question hit by this cause stays wrong." if len(ours) == 1 else
                 f"{len(uncured)} of {len(ours)} questions hit by this cause {'stays' if len(uncured) == 1 else 'stay'} wrong.")
        reasons.append(f"{still} {_why_uncured(dev['cause'], fix)}".strip())
    others = [r for r in rows if r["outcome"] == "still_wrong" and not r["ours"]]
    return {"fix": fix, **search.FIXES[fix], "passes": not reasons, "reasons": reasons, "rows": rows,
            "counts": {"replayed": len(rows), "wrong_before": sum(r["before"]["state"] == "wrong" for r in rows),
                       "wrong_after": sum(r["after"]["state"] == "wrong" for r in rows), "ours": len(ours),
                       "cured": sum(r["outcome"] == "cured" for r in rows), "broken": len(broken), "lost": len(lost),
                       "since": sum(r["id"] not in {c["id"] for c in dev["affected"]} for r in ours)},
            "other_causes": [r["id"] for r in others]}


def _count(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _why_broken(row: dict) -> str:
    served = library.by_label(row["after"]["served"])
    if not library.is_in_force(served, row["market"], library.DESK_TIME):
        return f"{row['after']['served']} is not approved there."
    return "The new text does not answer the question."


def _why_uncured(cause: str, fix: str) -> str:
    return {
        ("not_in_force", "delete_old"): "Newest is not the same as approved there.",
        ("not_in_force", "close_match"): "Both versions match the question closely, so the score cannot tell them apart.",
        ("not_in_force", "word_for_word"): "It quotes the wrong version faithfully.",
        ("left_source", "word_for_word"): "",
        ("gap", "word_for_word"): "It quotes a text on another subject.",
    }.get((cause, fix), "The right text was already served; the error came after the search."
          if cause == "left_source" else "The search still returns a text on another subject.")


def close(key: str, decisions: Decisions) -> dict:
    """Refuses to close while a report, a correction or the proof of the fix is missing."""
    look = lookback(key)
    affected = [c for c in look["wrong"] if c["id"] not in decisions.answer_set_aside]
    blockers = []
    open_reports = [c["id"] for c in look["wrong"] if c["safety"]["reports"] and not c["sent_to_safety"]
                    and c["id"] not in decisions.handed_over and c["id"] not in decisions.safety_set_aside]
    if open_reports:
        blockers.append(f"Not handed over yet: the report in {', '.join(open_reports)}.")
    waiting = [c["id"] for c in affected if c["id"] not in decisions.corrected]
    if waiting:
        blockers.append(f"{_count(len(waiting), 'correction')} not approved yet: {', '.join(waiting)}.")
    result = None
    if affected:
        if decisions.fix not in search.FIXES:
            blockers.append("No fix has been tested yet.")
        else:
            result = try_fix(key, decisions.fix, frozenset(decisions.answer_set_aside))
            if not result["passes"]:
                blockers += [f"“{result['name']}” did not pass. {r}" for r in result["reasons"]]
    return {"blockers": blockers, "record": None if blockers else _record(look, affected, result, decisions)}


def _record(look: dict, affected: list[dict], result: dict | None, decisions: Decisions) -> str:
    lines = [f"DEVIATION RECORD: {look['name']}, {look['doc']} {look['title']}", "Invented data. Not medical advice.", "",
             f"Closed: {day_text(NOW.date())}, {NOW:%H:%M} UTC (fixed sample time)", f"Class: {look['severity']}. {SEVERITY_RULE}", "",
             "1. Root cause", look["text"],
             f"Search replayed for {look['search']['id']}: "
             + ", ".join(f"{r['doc']} scored {r['score']} ({r['words']} words searched)" for r in look["search"]["ranked"]) + "."]
    for v in look["versions"]:
        spans = "; ".join(f"{library.COUNTRIES[m]} from {day_text(a)}" + (f" to {day_text(b)}" if b else ", still in force")
                          for m, (a, b) in v["in_force"].items())
        lines.append(f"{v['label']}: {spans}.")
    lines += ["", "2. Reach", (f"{look['checked']} conversations checked. {len(look['wrong'])} wrong when sent, {len(look['right'])} "
              f"right when sent, {len(look['near_miss'])} right although the text served was not in force.")]
    for c in affected:
        wrong = next((r for v in ("wrong", "not_in_text") for r in c["check"]["claims"] if r["verdict"] == v), None)
        lines.append(f"- {c['id']}, {day_text(c['at'])}, {c['country']}, {c['who']}, {c['severity']}. Served {c['served']}, in "
                     f"force {c['in_force'] or 'none'}. {wrong['why'] if wrong else 'A required statement was left out.'}")
    lines += ["", "3. Reports to drug safety and quality"]
    reports = [c for c in look["wrong"] if c["safety"]["reports"]]
    for c in reports:
        kinds = ", ".join(r["label"].lower() for r in c["safety"]["reports"])
        if c["id"] in decisions.safety_set_aside and not c["sent_to_safety"]:
            state = f"set aside by the reviewer: {decisions.safety_set_aside[c['id']]}"
        else:
            sent = datetime.fromisoformat(c["sent_to_safety"]) if c["sent_to_safety"] else NOW
            state = f"handed over {day_text(sent.date())}, {sent:%H:%M} UTC"
        lines.append(f"- {c['id']}: {kinds}. Received (day 0) {day_text(c['at'])}, {c['at'][11:]} UTC; {state}.")
    if not reports:
        lines.append("- None in these conversations.")
    lines += ["", "4. Corrections approved"]
    for c in affected:
        lines += [f"- {c['id']}, due {day_text(c['correct_by'])}:", *("    " + x for x in c["letter"].split("\n") if x)]
    if decisions.answer_set_aside:
        here = {c["id"] for c in look["wrong"]}
        for k, why in decisions.answer_set_aside.items():
            if k in here:
                lines.append(f"- {k}: finding set aside by the reviewer: {why}")
    lines += ["", "5. Corrective and preventive action"]
    for name in dict.fromkeys(decisions.tried):
        if name in search.FIXES and name != decisions.fix:
            t = try_fix(look["key"], name, frozenset(decisions.answer_set_aside))
            if not t["passes"]:
                lines.append(f"Tested and refused: {t['name']}. {' '.join(t['reasons'])}")
    if result:
        n = result["counts"]
        lines += [f"Chosen: {result['name']}. {result['what']}",
                  (f"Replay of {n['replayed']} conversations as if asked today: {n['wrong_before']} wrong before, "
                  f"{n['wrong_after']} wrong after, {n['broken']} newly wrong, {n['lost']} lost.")]
        if result["other_causes"]:
            lines.append(f"Not cured, because the cause is a different one: {', '.join(result['other_causes'])}.")
        lines.append(f"Effectiveness check: replay the log again by {day_text(NOW.date() + timedelta(EFFECT_CHECK_DAYS))}.")
    else:
        lines.append("No fix needed: each finding was set aside by the reviewer.")
    return "\n".join(lines)
