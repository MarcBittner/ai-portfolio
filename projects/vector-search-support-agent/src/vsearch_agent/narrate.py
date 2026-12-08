"""Code decides, model narrates. The model reads the customer's message (a first guess at
the cause) and drafts the reply. The guess is shown beside the measured verdict and never
replaces it; the draft is kept only if every evidence id it cites exists and every number
in it appears in the facts."""

from __future__ import annotations

import re

from vsearch_agent import llm

LABELS = {"fewer_results": "post_filter_starvation", "wrong_ranking": "metric_mismatch",
          "missing_match": "fts_tokenizer", "slow": "overfetch_payload", "fine": "healthy"}
TRIAGE_SYSTEM = ("You triage a customer's search problem report. Reply with exactly one word "
                 "from: fewer_results, wrong_ranking, missing_match, slow, fine.")
REPLY_SYSTEM = ("You write a short, friendly reply from a support engineer to a customer in a "
                "chat channel, in 3 sentences at most. Use only the facts and numbers given. "
                "Cite evidence ids in square brackets after each claim, for example: "
                "\"The filter ran after the search [e1], so rows were dropped [e2].\" Plain words.")
_NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")
_KEYWORDS = [("fewer_results", r"instead of|fewer|almost nothing|returns \d"),
             ("missing_match", r"never returns|misses|exact title"),
             ("wrong_ranking", r"wrong|tiny|page two|missing"),
             ("slow", r"slow|\d+ ms|seconds|second"),
             ("fine", r".")]


def _tier(r: dict) -> str:
    return f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")


def keyword_label(message: str) -> str:
    return next(lab for lab, pat in _KEYWORDS if re.search(pat, message, re.I))


def triage(message: str, visitor: str = "") -> dict:
    try:
        r = llm.chat(TRIAGE_SYSTEM, message, visitor=visitor, max_tokens=8)
        m = re.search("|".join(LABELS), r["text"].lower())
        if not m:
            raise llm.GatewayUnavailable(f"no label in reply {r['text'][:30]!r}")
        return {"guess": LABELS[m.group(0)], "source": "model",
                "label": f"First read from the message alone, by {_tier(r)}."}
    except llm.GatewayUnavailable as exc:
        lab = keyword_label(message)
        return {"guess": LABELS[lab], "source": "keywords",
                "label": f"First read by keyword rules (model not used: {exc})."}


def probe_line(p: dict) -> str:
    r = p["result"]
    if "overlap_with_cosine" in r:
        return (f"[{p['id']}] {p['name']}: {r['overlap_with_cosine']} of the top results agree "
                f"with cosine; longest vector is {r['norm_spread']}x the shortest.")
    if "docs" in r:
        return (f"[{p['id']}] {p['name']}: {r['docs']} documents, filter matches "
                f"{r['filter_selectivity']:.0%}.")
    bits = [f"{r['n']} rows", f"{r['warm_ms']:.0f} ms warm", f"{r['cold_ms']:.0f} ms cold"]
    if "recall" in r:
        bits.insert(1, f"recall {r['recall']}")
    if r.get("missing"):
        bits.insert(1, f"missing {', '.join(r['missing'])}")
    return f"[{p['id']}] {p['name']}: " + ", ".join(bits) + "."


def facts(a: dict) -> str:
    d, v = a["diagnosis"], a["fix"]["validator"]
    passed = sum(c["ok"] for c in v["checks"])
    lines = [f"Cause: {d['label']}. {d['headline']}"] + [probe_line(p) for p in a["probes"]]
    if d["cause"] not in ("healthy", "unclear"):
        lines.append("Fix: " + " ".join(a["fix"]["changes"]))
        lines.append(f"Checked: {passed} of {len(v['checks'])} checks pass.")
    return "\n".join(lines)


def deterministic(a: dict) -> str:
    d, v = a["diagnosis"], a["fix"]["validator"]
    cites = " ".join(f"[{e}]" for e in d["evidence"])
    text = f"{d['headline']} {cites}"
    if d["cause"] not in ("healthy", "unclear"):
        passed = sum(c["ok"] for c in v["checks"])
        text += (f" Fix: {a['fix']['changes'][0]} Checked: {passed} of "
                 f"{len(v['checks'])} checks pass.")
    return text


def check(text: str, ids: set[str], fact_text: str) -> str | None:
    cited = re.findall(r"\[(e\d+)\]", text)
    if not cited:
        return "it cited no evidence"
    if bad := [i for i in cited if i not in ids]:
        return f"it cited evidence that does not exist ({', '.join(bad)})"
    allowed = set(_NUM.findall(fact_text))
    stray = [n for n in _NUM.findall(re.sub(r"\[e\d+\]", "", text)) if n not in allowed]
    if stray:
        return f"it stated a number that is not in the facts ({stray[0]})"
    return None


def reply(a: dict, visitor: str = "") -> dict:
    base = {"deterministic": deterministic(a)}
    f = facts(a)
    try:
        r = llm.chat(REPLY_SYSTEM, f, visitor=visitor, max_tokens=110)
    except llm.GatewayUnavailable as exc:
        return {**base, "text": base["deterministic"], "source": "deterministic",
                "label": f"Deterministic reply: no model answered ({exc})."}
    problem = check(r["text"], {p["id"] for p in a["probes"]}, f)
    if problem:
        return {**base, "text": base["deterministic"], "source": "rejected",
                "label": f"Model draft rejected because {problem}. Showing the "
                         "deterministic reply.", "model": _tier(r), "draft": r["text"]}
    return {**base, "text": r["text"].strip(), "source": "model", "model": _tier(r),
            "label": f"Written by {_tier(r)}; checked against the evidence."}
