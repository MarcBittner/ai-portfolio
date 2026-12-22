"""Invented message-test results, a rule-based stand-in for two writer models, and simulated raters."""

import hashlib
import math
import re
import sqlite3
from functools import lru_cache

ISSUES = {
    "drug prices": ["cap insulin costs", "let Medicare negotiate prices", "crack down on drug middlemen"],
    "housing costs": ["build more starter homes", "limit corporate home buying", "help with down payments"],
    "rural hospitals": ["keep local emergency rooms open", "train more rural nurses", "protect maternity wards"],
    "school funding": ["raise teacher pay", "fund career training", "shrink class sizes"],
    "grocery prices": ["ban price gouging", "break up meatpacking monopolies", "cut tariffs on food"],
    "energy bills": ["cap utility rate hikes", "upgrade the power grid", "rebate home insulation"],
    "child care": ["cap child care fees", "expand the child tax credit", "open more day care slots"],
    "public safety": ["hire more detectives", "fund mental health responders", "trace illegal guns"],
}
AUDIENCES = [
    "voters under 35",
    "voters over 65",
    "non-college voters",
    "college graduates",
    "rural voters",
    "suburban independents",
    "union households",
]
ALL = "all voters"
WAVES = {1: "March 2027", 2: "October 2027"}
CONFIGS = [(k, cur, aud, strict) for k in (3, 6, 12) for cur in (False, True) for aud in (False, True) for strict in (False, True)]
EVAL_CONFIGS = [(3, False, False, False), (6, False, False, False), (6, True, False, True), (6, True, True, False)]
RUBRIC = ("accurate", "grounded", "useful")
WRITERS = {"a": "Model A (in production)", "b": "Model B (candidate)"}


def roll(*key) -> float:
    return int.from_bytes(hashlib.sha256("|".join(map(str, key)).encode()).digest()[:6], "big") / 2**48


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z]+|\d+(?:\.\d+)?", text.lower())


@lru_cache(maxsize=1)
def db() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:", check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE result(id TEXT PRIMARY KEY, issue TEXT, audience TEXT, message TEXT, lift REAL, n INT, wave INT)")
    i = 0
    for issue, messages in ISSUES.items():
        for audience in [*AUDIENCES, ALL]:
            for message in messages:
                base = 1.0 + 5.0 * roll("lift", issue, audience, message)
                for wave in WAVES:
                    i += 1
                    lift = base + (3.0 * roll("drift", issue, audience, message) - 1.2 if wave == 1 else 0)
                    n = 400 + int(900 * roll("n", i))
                    con.execute(
                        "INSERT INTO result VALUES (?,?,?,?,?,?,?)",
                        (f"S-{i:03d}", issue, audience, message, round(max(lift, 0.3), 1), n, wave),
                    )
    con.commit()
    return con


def passage(r) -> str:
    return (
        f"Message test, {WAVES[r['wave']]}. Among {r['audience']} on {r['issue']}, the message "
        f"'{r['message']}' moved support by +{r['lift']} points (n={r['n']})."
    )


@lru_cache(maxsize=1)
def index():
    rows = [dict(r) for r in db().execute("SELECT * FROM result ORDER BY id")]
    docs = [tokens(passage(r)) for r in rows]
    df: dict[str, int] = {}
    for d in docs:
        for t in set(d):
            df[t] = df.get(t, 0) + 1
    idf = {t: math.log(len(docs) / c) for t, c in df.items()}
    vecs = []
    for d in docs:
        v = {t: d.count(t) * idf[t] for t in set(d)}
        norm = math.sqrt(sum(x * x for x in v.values()))
        vecs.append({t: x / norm for t, x in v.items()})
    return rows, vecs, idf


def retrieve(question: str, audience: str, k: int, current_only: bool, audience_filter: bool) -> list[dict]:
    rows, vecs, idf = index()
    q = {t: idf.get(t, 0.0) for t in set(tokens(question))}
    scored = []
    for r, v in zip(rows, vecs):
        if (current_only and r["wave"] != 2) or (audience_filter and r["audience"] != audience):
            continue
        scored.append((-sum(w * v.get(t, 0.0) for t, w in q.items()), r["id"], r))
    return [r for _, _, r in sorted(scored, key=lambda s: s[:2])[:k]]


def question_text(issue: str, audience: str, variant: int) -> str:
    if variant == 0:
        return f"Which message on {issue} moves {audience} most?"
    return f"What should we say to {audience} about {issue}?"


def write(writer: str, issue: str, audience: str, variant: int, config) -> dict:
    """Rule-based stand-in for a language model: takes the biggest lift in its context, with model-typical slips."""
    k, current_only, audience_filter, strict = config
    question = question_text(issue, audience, variant)
    context = retrieve(question, audience, k, current_only, audience_filter)
    same_issue = [r for r in context if r["issue"] == issue] or context
    src = max(same_issue, key=lambda r: (r["lift"], r["id"]))
    key = (writer, question, src["id"], strict)
    named = src["audience"]
    if named != audience and roll("swap", *key) < {"a": 0.45, "b": 0.3}[writer] * (0.4 if strict else 1):
        named = audience
    figure = src["lift"]
    if roll("slip", *key) < (0.14 if writer == "a" else 0.08):
        figure = round(figure + (1 if roll("sign", *key) < 0.5 else -1) * (0.3 + 0.9 * roll("size", *key)), 1)
    extra = ""
    if writer == "a":
        text = f"Lead with '{src['message']}'. Among {named} it moved support by +{figure} points (n={src['n']})."
        if roll("over", *key) < (0.03 if strict else 0.1):
            extra = f" It is the clear choice for {named}."
    else:
        shown = f"about +{round(figure * 2) / 2:g}"
        text = f"Our read: run '{src['message']}'. Testing with {named} shows {shown} points of movement."
        if roll("over", *key) < (0.04 if strict else 0.4):
            tail = ["This will win them over.", "Expect it to work with every group.", "This locks in the race."]
            extra = " " + tail[int(roll("tail", *key) * len(tail))]
    return {
        "question": question,
        "issue": issue,
        "audience": audience,
        "text": f"{text}{extra} [{src['id']}]",
        "named": named,
        "figure": float(shown.split("+")[1]) if writer == "b" else figure,
        "message": src["message"],
        "source": src,
        "context_ids": [r["id"] for r in context],
        "overreach": bool(extra),
    }


def truth(a: dict) -> dict:
    src = a["source"]
    current = db().execute(
        "SELECT message, lift FROM result WHERE wave = 2 AND issue = ? AND audience = ? ORDER BY lift DESC",
        (a["issue"], a["audience"]),
    ).fetchall()
    cited_now = db().execute(
        "SELECT lift FROM result WHERE wave = 2 AND issue = ? AND audience = ? AND message = ?",
        (src["issue"], a["named"], a["message"]),
    ).fetchone()
    return {
        "accurate": abs(a["figure"] - cited_now["lift"]) <= 0.3,
        "grounded": a["named"] == src["audience"] and abs(a["figure"] - src["lift"]) <= 0.3 and not a["overreach"],
        "useful": src["issue"] == a["issue"] and a["named"] == a["audience"] == src["audience"] and a["message"] in {r["message"] for r in current if r["lift"] == current[0]["lift"]},
    }


def rate(a: dict, key: str) -> list[dict]:
    t = truth(a)
    noise = {"accurate": 0.04, "grounded": 0.06, "useful": 0.08}
    return [{d: t[d] != (roll("rater", i, key, d) < noise[d]) for d in RUBRIC} for i in range(3)]


@lru_cache(maxsize=2)
def eval_set(writer: str) -> tuple[dict, ...]:
    out, seen = [], set()
    pairs = [(i, a) for i in ISSUES for a in AUDIENCES]
    pairs.sort(key=lambda p: roll("split", *p))
    cut1, cut2 = int(len(pairs) * 0.55), int(len(pairs) * 0.7)
    for p, (issue, audience) in enumerate(pairs):
        split = "train" if p < cut1 else "calibrate" if p < cut2 else "test"
        for variant in (0, 1):
            for config in EVAL_CONFIGS:
                a = write(writer, issue, audience, variant, config)
                if (a["question"], a["text"]) in seen:
                    continue
                seen.add((a["question"], a["text"]))
                key = f"{writer}-{len(out) + 1:03d}"
                raters = rate(a, f"{a['question']}|{a['text']}")
                label = {d: sum(r[d] for r in raters) >= 2 for d in RUBRIC}
                out.append({**a, "id": key, "split": split, "raters": raters, "label": label})
    return tuple(out)
