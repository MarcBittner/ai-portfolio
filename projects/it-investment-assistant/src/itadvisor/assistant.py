"""A question goes in. Embeddings pick the asset, the graph and rules compute the facts, the model only phrases
them. Its reply is shown only if every asset and number in it comes from those facts."""

from __future__ import annotations

import json
import os
import re
import urllib.request

from . import embed, rules
from .graph import Graph

TIMEOUT = 40
SYSTEM = ("You are an IT investment assistant. Using only the FACTS, answer the question in at most two short sentences. "
          "Refer to systems by the ids given and name every system the FACTS list. "
          "Add no numbers and no systems that are not in the FACTS.")


def intent(question: str) -> str:
    q = question.lower()
    if re.search(r"\b(should|recommend|invest|replace|retire|keep|consolidate|fund)", q):
        return "advice"
    if re.search(r"(depend(s)? on\??$|does .* (depend|rely|need)|\bneeds?\b|relies on\??$|rely on\??$|upstream)", q) \
            and not re.search(r"what (depends|relies)", q):
        return "needs"
    return "impact"


def resolve(g: Graph, question: str) -> dict:
    ranked = embed.rank(question, {x: rules.doc(g, x) for x in g.assets})
    floor, _ = embed.thresholds()
    candidates = [{"id": x, "score": round(s, 3)} for x, s in ranked[:3]]
    return {"asset": ranked[0][0] if ranked[0][1] >= floor else None, "candidates": candidates, "floor": floor}


def compute(g: Graph, x: str, kind: str) -> dict:
    a = g.assets[x]
    if kind == "advice":
        rec = next(r for r in rules.recommend(g) if r["id"] == x)
        why = "; ".join(f["why"] for f in rec["fired"]) or "no rule fired"
        text = f"{x} ({a.name}): the rules say {rec['action']}, {rec['because']}. Reasons: {why}."
        return {"text": text, "ids": [x], "paths": [], "rec": rec}
    paths = g.impact(x) if kind == "impact" else g.needs(x)
    ids = sorted(paths, key=lambda i: (len(paths[i]), i))
    shown = []
    for i in ids:
        p = paths[i]
        edge = (p[-1], p[-2]) if kind == "impact" else (p[-2], p[-1])
        shown.append({"id": i, "path": p, "evidence": g.edges[edge]})
    if not ids:
        text = f"Nothing in the exports depends on {x}." if kind == "impact" else f"{x} depends on nothing in the exports."
    elif kind == "impact":
        text = f"{len(ids)} systems depend on {x} and are affected if it fails: {', '.join(ids)}."
    else:
        text = f"{x} depends on {len(ids)} systems: {', '.join(ids)}."
    return {"text": text, "ids": [x, *ids], "paths": shown}


def reversed_direction(reply: str, kind: str, names: list[str]) -> bool:
    """True when the sentence turns the dependency round: the asked system "depends on" its own dependents,
    or something "depends on" it when the question was what it needs."""
    asked = "|".join(re.escape(n.lower()) for n in names)
    for sentence in re.split(r"(?<=[.!?])\s+", reply.lower()):
        verb = re.search(r"\b(?:depends?|depending|relies|rely|reliant|dependent) (?:up)?on\b|\brequires?\b|\bneeds?\b", sentence)
        if not verb:
            continue
        before, after = sentence[:verb.start()], sentence[verb.end():]
        subject_is_asked = re.search(rf"^\W*(?:the )?(?:{asked})(?![\w-])[^,]{{0,30}}$", before)
        object_is_asked = re.search(rf"^\W*(?:the )?(?:{asked})(?![\w-])", after)
        if (kind == "impact" and subject_is_asked) or (kind == "needs" and object_is_asked):
            return True
    return False


def claims_all_direct(reply: str, paths: list[dict]) -> bool:
    low = reply.lower()
    return (any(len(p["path"]) > 2 for p in paths) and bool(re.search(r"\bdirect(?:ly)?\b", low))
            and not re.search(r"\bindirect|\bthrough\b|\bvia\b", low))


def violations(reply: str, facts: str, ids: list[str], all_ids) -> list[str]:
    found = []
    low = reply.lower()
    for i in all_ids:
        if i not in ids and re.search(rf"(?<![\w-]){re.escape(i.lower())}(?![\w-])", low):
            found.append(f"names {i}, which is not in the facts")
    extra = set(re.findall(r"\d+", reply.replace(",", ""))) - set(re.findall(r"\d+", facts.replace(",", "")))
    if extra:
        found.append("states numbers not in the facts: " + ", ".join(sorted(extra)))
    if not any(i.lower() in low for i in ids):
        found.append("names none of the systems in question")
    if len(reply) > 700:
        found.append("too long")
    return found


def prompt(question: str, kind: str, res: dict) -> str:
    user = f"QUESTION: {question[:300]}\nFACTS: {res['text']}"
    if kind != "advice" and res["ids"][1:]:
        # The small fallback model drops dependants unless handed the sentence to fill.
        x, listed = res["ids"][0], ", ".join(res["ids"][1:])
        form = f"If {x} fails, it affects {listed}." if kind == "impact" else f"{x} depends on {listed}."
        user += f"\nAnswer with one sentence of this form: {form}"
    return user


def _call(user: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
                              "max_tokens": 160, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", ""))


def ask(g: Graph, question: str, use_model: bool = True, visitor: str = "") -> dict:
    kind = intent(question)
    found = resolve(g, question)
    out = {"question": question, "intent": kind, "retrieval": found, "backend": embed.backend()}
    if found["asset"] is None:
        out.update(abstained=True, answer="I cannot tie that question to any system in the exports, so I will not guess.",
                   tier="none", label="no model call: nothing to ground an answer on", paths=[])
        return out
    res = compute(g, found["asset"], kind)
    out.update(abstained=False, paths=res["paths"], facts=res["text"], answer=res["text"], tier="offline",
               label="deterministic answer (model switched off or not configured)", rejected=[])
    if not (use_model and os.environ.get("LLM_GATEWAY_URL")):
        return out
    try:
        reply, tier, label = _call(prompt(question, kind, res), visitor)
    except Exception as exc:  # any gateway failure keeps the deterministic answer
        out["label"] = f"model unavailable ({type(exc).__name__}): deterministic answer"
        return out
    if tier == "offline" or not reply:
        out["label"] = (label or "gateway offline tier") + ": deterministic answer"
        return out
    bad = violations(reply, res["text"], res["ids"], g.assets)
    asset = g.assets[found["asset"]]
    if kind != "advice" and reversed_direction(reply, kind, [asset.id, asset.name]):
        bad.append("turns the dependency the wrong way round")
    if claims_all_direct(reply, res["paths"]):
        bad.append("calls indirect links direct")
    left_out = [i for i in res["ids"][1:] if i.lower() not in reply.lower()]
    if left_out:
        bad.append("leaves out " + ", ".join(left_out))
    out.update(tier=tier, label=label, rejected=bad)
    if bad:
        out["model_reply"] = reply
    else:
        out["answer"] = reply
    return out
