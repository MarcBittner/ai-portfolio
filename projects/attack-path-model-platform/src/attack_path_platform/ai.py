"""The two model calls. The model proposes; code checks every id and label it
returns and falls back to the deterministic answer, saying so."""

from __future__ import annotations

import json
import re
from functools import lru_cache

from . import embed, llm, platform, scenarios


@lru_cache(maxsize=1)
def index() -> embed.Index:
    return embed.Index(embed.corpus())


def _json(text: str) -> dict:
    m = re.search(r"\{.*?\}", text, re.S)
    if not m:
        raise ValueError("no JSON object in the reply")
    d = json.loads(m.group(0))
    if not isinstance(d, dict):
        raise ValueError("reply is not an object")
    return d


def knn_vote(neighbours: list[dict]) -> tuple[str, float]:
    votes: dict[str, float] = {}
    for n in neighbours:
        votes[n["label"]] = votes.get(n["label"], 0.0) + n["similarity"]
    label = max(votes, key=lambda x: votes[x])
    return label, votes[label] / (sum(votes.values()) or 1)


def classify(text: str, visitor: str = "", use_model: bool = True) -> dict:
    ix = index()
    near = [{**ix.assets[i], "similarity": round(s, 3)} for i, s in ix.search(text, 5)]
    out = {"neighbours": near}
    if not near or near[0]["similarity"] < 0.2:
        return {**out, "label": "unknown", "source": "abstained",
                "why": "nothing in the labelled inventory is similar enough", "model_note": ""}
    label, share = knn_vote(near)
    base = {**out, "label": label, "source": "neighbour vote",
            "why": f"{share:.0%} of similarity weight among the 5 nearest labelled assets"}
    if not use_model:
        return {**base, "model_note": "model not asked"}
    system = ("You classify one network asset. Reply with only JSON: "
              '{"label": one of ' + json.dumps(list(embed.LABELS) + ["unknown"])
              + ', "cite": id of the most similar example, "why": under 10 words}')
    prompt = "Examples:\n" + "\n".join(
        f"{n['id']} [{n['label']}] {n['text']}" for n in near) + f"\nAsset: {text[:300]}"
    try:
        reply = llm.chat(system, prompt, visitor, max_tokens=60)
        d = _json(reply["text"])
        cited = {n["id"]: n["label"] for n in near}
        if d.get("label") not in (*embed.LABELS, "unknown"):
            raise ValueError("label outside the schema")
        if d["label"] != "unknown" and cited.get(d.get("cite")) != d["label"]:
            raise ValueError("cited example is missing or has a different label")
    except llm.GatewayUnavailable as exc:
        return {**base, "model_note": f"model unavailable ({exc}); neighbour vote shown"}
    except ValueError as exc:
        return {**base, "model_note": f"model answer rejected: {exc}; neighbour vote shown"}
    return {**out, "label": d["label"], "source": "model", "why": str(d.get("why", ""))[:200],
            "model_note": f"checked against {d.get('cite')}", "model": reply["model"],
            "tier": reply["tier"], "tier_label": reply["label"]}


def rule_triage(report: dict) -> dict:
    flagged = [t for t in report["features"] if t["status"] != "ok"]
    if not flagged:
        return {"verdict": "healthy", "change": None, "why": "no feature moved"}
    broken = [t for t in flagged if t["status"] in ("range", "stale")]
    owners = [t["owner"] for t in (broken or flagged)]
    if "asset-classifier" in owners or not broken:
        hit = next((c for c, text in scenarios.CHANGE_LOG if "onboarded" in text), None)
    else:
        hit = next((c for c, text in scenarios.CHANGE_LOG
                    if any(o in text for o in owners)), None)
    worst = (broken or flagged)[0]
    return {"verdict": "pipeline_fault" if broken else "real_shift", "change": hit,
            "why": f"{worst['feature']} is {worst['status']} (PSI {worst['psi']})"}


def triage(name: str, visitor: str = "") -> dict:
    report = platform.nightly(name)
    rule = rule_triage(report)
    base = {**rule, "source": "rules", "report_action": report["action"]}
    flagged = [t for t in report["features"] if t["status"] != "ok"]
    if not flagged:
        return {**base, "model_note": "nothing to explain; model not asked"}
    system = ("You triage a feature drift alert. range or stale means pipeline_fault; "
              "drift alone with a matching business change means real_shift. Always pick the "
              "change that names the flagged feature's source or explains the new values. "
              'Reply with only JSON: {"verdict": "pipeline_fault"|"real_shift", '
              '"change": change id, "why": under 12 words}')
    prompt = ("Flagged features:\n" + "\n".join(
        f"{t['feature']} from {t['owner']}: status={t['status']} train_mean={t['train_mean']} "
        f"batch_mean={t['batch_mean']} stale_share={t['stale']}" for t in flagged)
        + "\nRecent changes:\n" + "\n".join(f"{c}: {x}" for c, x in scenarios.CHANGE_LOG))
    try:
        reply = llm.chat(system, prompt, visitor, max_tokens=140)
        d = _json(reply["text"])
        if d.get("verdict") not in ("pipeline_fault", "real_shift"):
            raise ValueError("verdict outside the schema")
        if d.get("change") not in (None, *(c for c, _ in scenarios.CHANGE_LOG)):
            raise ValueError("cites a change that is not in the log")
        if report["action"] == "quarantine" and d["verdict"] != "pipeline_fault":
            raise ValueError("contradicts a broken contract")
        if report["action"] == "quarantine" and d.get("change") not in (None, rule["change"]):
            raise ValueError(f"{d['change']} is not about the broken feed")
    except llm.GatewayUnavailable as exc:
        return {**base, "model_note": f"model unavailable ({exc}); rule answer shown"}
    except ValueError as exc:
        return {**base, "model_note": f"model answer rejected: {exc}; rule answer shown"}
    return {"verdict": d["verdict"], "change": d.get("change"), "why": str(d.get("why", ""))[:300],
            "source": "model", "report_action": report["action"], "model": reply["model"],
            "tier": reply["tier"], "tier_label": reply["label"],
            "model_note": "verdict and change id checked by code" + (
                f"; the rules point to {rule['change']}" if d.get("change") != rule["change"]
                else "")}
