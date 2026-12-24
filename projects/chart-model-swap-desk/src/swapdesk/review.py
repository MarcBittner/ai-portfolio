"""Verdict for each question, the reasons in words, the routes and the release note."""

import json
import re

from .engine import Z, chance, charts_needed, judge, next_case, side
from .models import Desk, Question, Settings

COMMON = set(["a", "about", "after", "again", "all", "alone", "also", "an", "and", "are", "as", "at", "be", "been", "before", "both", "but", "by", "can", "day", "days", "did", "do", "does", "each", "feet", "for", "from", "had", "has", "have", "he", "her", "him", "his", "hour", "hours", "in", "into", "is", "it", "its", "last", "man", "minutes", "month", "months", "more", "no", "none", "not", "now", "of", "off", "old", "on", "one", "only", "or", "out", "over", "per", "she", "since", "so", "still", "than", "that", "the", "their", "them", "then", "there", "they", "this", "three", "to", "today", "too", "two", "up", "was", "week", "weeks", "were", "when", "which", "who", "will", "with", "woman", "year", "years", "yes", "yesterday"])


def per_thousand(share: float) -> str:
    return f"{abs(share) * 1000:.1f}".removesuffix(".0")


def count(n: int, one: str, many: str | None = None) -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def telling_words(q: Question) -> list[dict]:
    """Words in most of the candidate's harmful misses and in few of the other charts read: a lead, not a cause."""
    misses, others = [], []
    for c in q.cases:
        if c.answer in (None, "unclear") or not c.text:
            continue
        words = {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'-]{2,}", c.text)} - COMMON
        (misses if side(q, c) == "new" and c.answer != q.harmful else others).append(words)
    if len(misses) < 3 or len(others) < 3:
        return []
    found = []
    for w in sorted(set().union(*misses)):
        hit, rest = sum(w in m for m in misses), sum(w in o for o in others)
        if hit >= 3 and hit / len(misses) >= 0.6 and rest / len(others) <= 0.2:
            found.append({"word": w, "misses": hit, "of_misses": len(misses), "others": rest, "of_others": len(others)})
    return sorted(found, key=lambda f: (f["others"] / f["of_others"] - f["misses"] / f["of_misses"], f["word"]))[:3]


def reason(q: Question, s: Settings, j, needed: int | None, waiting: str | None) -> str:
    """The counts by model appear only with a verdict: before it they would tell the reader which model said what."""
    limit = f"{s.limit:g}"
    seen = f"Harmful misses: {j.harm_new} by the candidate alone, {j.harm_old} by the current model alone."
    if j.unread == len(q.cases):
        seen = "No chart needs reading."
    loose = j.unread + j.unclear
    if j.verdict == "switch":
        tail = f"At most {per_thousand(j.high)} more in 1,000 charts, under your limit of {limit}." if j.high > 0 else "The candidate misses fewer, even at the cautious end."
        return f"{seen} {tail}" if q.cases else f"The two models never disagree in {q.charts:,} charts. {tail}"
    if j.verdict == "keep":
        odds = chance(j.harm_new, j.harm_old)
        rare = f"{100 * odds:.0f} in 100" if odds >= 0.01 else "less than 1 in 100"
        return f"{seen} If both were equally careful, a split like this or worse would come up {rare} times."
    if j.verdict == "open":
        if needed is None:
            if (j.harm_new - j.harm_old) / q.charts < s.limit / 1000:
                return f"{seen} That is so close to your limit of {limit} in 1,000 charts that reading more would hardly settle it."
            return f"{seen} At this rate the candidate adds {limit} or more in 1,000 charts, so more charts would not clear it."
        return f"{seen} It could still add {per_thousand(j.high)} in 1,000 charts, over your limit of {limit}. At the same rates it takes {needed:,} charts to clear it, not {q.charts:,}."
    if waiting is None:
        return f"{count(j.unclear, 'note does', 'notes do')} not say, and the verdict depends on {'it' if j.unclear == 1 else 'them'}. Look in the full chart."
    if loose == len(q.cases):
        return f"{count(loose, 'chart')} to judge at most. The other {q.charts - loose:,} got the same answer from both models."
    return f"{len(q.cases) - j.unread} of {len(q.cases)} disagreements read. {count(j.unread, 'unread chart')} could still change the verdict."


def hours_a_month(q: Question, s: Settings, j) -> list[int]:
    """Extra staff hours from needless yes or no answers, lowest and highest the unread charts allow."""
    new = sum(1 for c in q.cases if c.answer in (None, "unclear") and side(q, c) == "new")
    old = sum(1 for c in q.cases if c.answer in (None, "unclear") and side(q, c) == "old")
    net = j.fuss_new - j.fuss_old
    return [round(n / q.charts * s.volume * s.minutes / 60) for n in (net - new, net + old)]


def fill(q: Question, s: Settings) -> Question:
    """Reads on with the sample reader's answers, in the desk's order, until the verdict is fixed."""
    q = q.model_copy(deep=True)
    limit, z = s.limit / 1000, Z[s.sureness]
    by_id = {c.id: c for c in q.cases if c.sample_answer}
    while judge(q, limit, z).verdict is None and (c := by_id.get(next_case(q, limit, z) or "")):
        c.answer = c.sample_answer
    return q


def look(q: Question, s: Settings) -> dict:
    limit, z = s.limit / 1000, Z[s.sureness]
    j = judge(q, limit, z)
    waiting = next_case(q, limit, z) if j.verdict is None else None
    needed = charts_needed(j.harm_new, j.harm_old, q.charts, limit, z) if j.verdict == "open" else None
    return {
        "id": q.id, "verdict": j.verdict, "harm_new": j.harm_new, "harm_old": j.harm_old, "read": len(q.cases) - j.unread,
        "unread": j.unread, "unclear": j.unclear, "disagreements": len(q.cases), "next": waiting, "needed": needed,
        "why": reason(q, s, j, needed, waiting), "extra_hours": hours_a_month(q, s, j),
        "words": telling_words(q) if j.verdict in ("keep", "open") else [],
    }


HEADS = {"switch": "moves to the candidate", "keep": "stays on the current model", "open": "stays on the current model, not shown to be safe",
         None: "not decided, stays on the current model"}


def memo(desk: Desk, rows: list[dict], saves: float) -> str:
    s = desk.settings
    lines = [f"Model swap, limit {s.limit:g} more harmful misses in 1,000 charts, {s.sureness}% sure"]
    if s.limit_moved:
        lines.append("Careful: the limit was changed after charts had been read. A limit chosen after seeing answers proves less.")
    for q, r in zip(desk.questions, rows, strict=True):
        lines += ["", f"{q.name}: {HEADS[r['verdict']]}.", r["why"],
                  f"A harmful miss is a \"{q.harmful}\" where \"{'no' if q.harmful == 'yes' else 'yes'}\" is right. {r['read']} of {r['disagreements']} disagreements read."]
        if r["verdict"] == "switch":
            low, high = r["extra_hours"]
            lines.append(f"Staff time for needless answers: {hours_text(low, high)}.")
        lines += [f"Lead for the fix: \"{w['word']}\" is in {w['misses']} of {w['of_misses']} of its misses and in {w['others']} of {w['of_others']} other charts read." for w in r["words"][:1]]
    lines += ["", f"Saves ${saves:,.0f} a month at {s.volume:,} answers for each question. A moved answer takes {s.candidate_seconds:g} seconds, not {s.current_seconds:g}.",
              "Not covered: mistakes both models make on the same chart. This compares the two, it does not say how good either is."]
    return "\n".join(lines)


def hours_text(low: float, high: float) -> str:
    def one(h: float) -> str:
        return f"{abs(h):,} {'fewer' if h < 0 else 'more'}" if h else "0"

    if low == high:
        return f"{one(low)} staff hours a month" if low else "the same staff time"
    # "between 0 and 33 more", but "between 40 fewer and 0 more"
    return f"between {one(low)} and {one(high) if high else '0 more'} staff hours a month"


def test_set(desk: Desk) -> str:
    return "\n".join(json.dumps({"chart": c.id, "question": q.id, "expected": c.answer, "text": c.text}, ensure_ascii=False)
                     for q in desk.questions for c in q.cases if c.answer in ("yes", "no"))


def review(desk: Desk) -> dict:
    s = desk.settings
    rows = [look(q, s) for q in desk.questions]
    moved = sum(r["verdict"] == "switch" for r in rows)
    each = s.volume / 1000 * (s.current_price - s.candidate_price)
    saves = moved * each
    return {
        "questions": rows, "charts": max(q.charts for q in desk.questions), "answers": sum(q.charts for q in desk.questions),
        "disagreements": sum(r["disagreements"] for r in rows), "read": sum(r["read"] for r in rows),
        "routes": {r["id"]: "candidate" if r["verdict"] == "switch" else "current" for r in rows},
        "saves": saves, "could_save": len(rows) * each, "memo": memo(desk, rows, saves), "test_set": test_set(desk),
    }
