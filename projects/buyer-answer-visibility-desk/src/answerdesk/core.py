import re
from urllib.parse import urlsplit

from . import data

WRONG = {
    "offline": r"(does not|doesn't|cannot|can't) work offline|no offline",
    "soc2": r"(no|without|lacks( a)?) SOC ?2|not SOC ?2",
    "quickbooks": r"(does not|doesn't) (connect|integrate|sync)[^.]*QuickBooks|no QuickBooks",
}


def domain(url: str) -> str:
    try:
        host = urlsplit(url if "//" in url else "//" + url).hostname or ""
    except ValueError:
        return ""
    return host.removeprefix("www.")


def wrong_facts(text: str) -> list[dict]:
    """Only sentences that name the brand are judged; a price belongs to the brand named last before it."""
    found = []
    for sentence in re.split(r"(?<=[.!?;])\s+|\n+", text):
        if not re.search(rf"\b{data.BRAND}\b", sentence, re.I):
            continue
        for key, pattern in WRONG.items():
            if re.search(pattern, sentence, re.I):
                found.append({"fact": data.FACTS[key], "said": sentence.strip()})
        names = "|".join([data.BRAND, *data.RIVALS])
        for price in re.finditer(r"\$(\d+)", sentence):
            named = re.findall(rf"\b({names})\b", sentence[: price.start()], re.I)
            if named and named[-1].lower() == data.BRAND.lower() and int(price.group(1)) != data.PRICE:
                found.append({"fact": data.FACTS["price"], "said": sentence.strip()})
    return found


def score(text: str, sources: list[str]) -> dict:
    at = {}
    for name in [data.BRAND, *data.RIVALS]:
        hit = re.search(rf"\b{name}\b", text, re.I)
        if hit:
            at[name] = hit.start()
    order = sorted(at, key=at.get)
    named = data.BRAND in at
    first = bool(order) and order[0] == data.BRAND
    domains = sorted({d for d in map(domain, sources) if d})
    own = named and data.OWN_DOMAIN in domains
    return {
        "named": named,
        "first": first,
        "own_cited": own,
        "points": 50 * named + 30 * first + 20 * own,
        "order": order,
        "domains": domains,
        "wrong": wrong_facts(text),
    }


def _summary(cells: list[dict]) -> dict:
    n = len(cells)
    return {
        "score": round(sum(c["points"] for c in cells) / n),
        "named": sum(c["named"] for c in cells),
        "first": sum(c["first"] for c in cells),
        "own_cited": sum(c["own_cited"] for c in cells),
        "wrong": sum(len(c["wrong"]) for c in cells),
        "answers": n,
    }


def _cells(edits: dict) -> list[dict]:
    cells = []
    for q in data.QUESTIONS:
        for engine in data.ENGINES:
            answer = edits.get((q, engine), data.ANSWERS[q][engine])
            cells.append({"q": q, "engine": engine, "edited": (q, engine) in edits, **answer,
                          **score(answer["text"], answer["sources"])})
    return cells


def _actions(cells: list[dict]) -> list[dict]:
    actions = []
    for c in cells:
        for w in c["wrong"]:
            where = ", ".join(c["domains"]) or "no source given"
            actions.append({"kind": "Correct a wrong fact", "weight": 100,
                            "do": f"{c['engine']} said “{w['said']}” The fact: {w['fact']}. "
                                  f"Sources on that answer: {where}. State the fact on our own page and "
                                  "ask those sources to correct theirs."})
    how = {
        "review site": "ask customers for reviews there and complete the product profile",
        "list article": "send the author the product facts and ask to be assessed for the list",
        "forum": "answer the open threads under the company's own name",
        "trade press": "offer a how-to article with a named author",
        "rival site": "publish a fair comparison page that answers the same question",
    }
    gaps: dict[str, set] = {}
    for c in cells:
        if not c["named"]:
            for d in c["domains"]:
                gaps.setdefault(d, set()).add((c["q"], c["engine"]))
    for d, hits in sorted(gaps.items(), key=lambda g: (-len(g[1]), g[0])):
        kind = data.SOURCES.get(d, "other source")
        if kind == "own site":
            continue
        actions.append({"kind": "Get onto a source", "weight": len(hits),
                        "do": f"{d} ({kind}) is cited on {len(hits)} answer(s) that leave {data.BRAND} out: "
                              f"{how.get(kind, 'check what it says and whether it can list the product')}."})
    for q, label in data.QUESTIONS.items():
        of_q = [c for c in cells if c["q"] == q]
        if not any(c["named"] for c in of_q):
            actions.append({"kind": "Write the answer page", "weight": 50,
                            "do": f"No assistant names {data.BRAND} for “{label}” Publish a page that asks "
                                  "this question in a heading and answers it in the first 60 words."})
        elif not any(c["own_cited"] for c in of_q):
            actions.append({"kind": "Make our page quotable", "weight": 1,
                            "do": f"{data.BRAND} is named for “{label}” but our site is never cited. "
                                  "Run the page check below on the page that should be."})
    return sorted(actions, key=lambda a: -a["weight"])


def audit(edits: dict | None = None) -> dict:
    edits = edits or {}
    cells = _cells(edits)
    share = {n: sum(n in c["order"] for c in cells) for n in [data.BRAND, *data.RIVALS]}
    sources: dict[str, dict] = {}
    for c in cells:
        for d in c["domains"]:
            row = sources.setdefault(d, {"domain": d, "kind": data.SOURCES.get(d, "other source"),
                                         "with_brand": 0, "without_brand": 0})
            row["with_brand" if c["named"] else "without_brand"] += 1
    actions = _actions(cells)
    total = _summary(cells)
    plan = [f"AI visibility work list for {data.BRAND} (made-up data)",
            f"Score {total['score']}/100. Named in {total['named']} of {total['answers']} answers, first in "
            f"{total['first']}, own site cited in {total['own_cited']}, wrong facts {total['wrong']}.", ""]
    plan += [f"{i}. {a['kind']}: {a['do']}" for i, a in enumerate(actions, 1)]
    return {
        "total": total,
        "baseline": _summary(_cells({})),
        "engines": {e: _summary([c for c in cells if c["engine"] == e]) for e in data.ENGINES},
        "share": share,
        "sources": sorted(sources.values(), key=lambda r: (-r["without_brand"], -r["with_brand"], r["domain"])),
        "actions": actions,
        "plan": "\n".join(plan),
        "cells": cells,
    }
