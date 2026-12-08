"""Shared gateway client with an honest offline fallback. Code computes; the model only narrates."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

RETRIES = 3


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 60) -> dict | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}], "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    for attempt in range(RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "90"))) as r:
                d = json.loads(r.read())
            return {"text": d["choices"][0]["message"]["content"].strip(), "tier": d.get("x_tier", "unknown"),
                    "label": d.get("x_label", ""), "model": d.get("model", "")}
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < RETRIES and _retryable(e):
                time.sleep(min(int(e.headers.get("Retry-After", "5") or 5), 10))
                continue
            return {"text": "", "tier": "busy" if e.code == 429 else "error",
                    "label": "the shared model lane is busy right now" if e.code == 429 else f"gateway HTTP {e.code}",
                    "model": ""}
        except Exception:
            return None
    return None


def _retryable(e: urllib.error.HTTPError) -> bool:
    try:
        return bool(json.loads(e.read()).get("error", {}).get("retryable"))
    except Exception:
        return False


JUDGE_SYSTEM = ("You check a support agent's answer against the tool results. Reply SUPPORTED or UNSUPPORTED, "
                "then one short sentence.")


def llm_judge(trace: dict, visitor: str = "") -> dict:
    tools = "; ".join(f"{s['name']} -> {json.dumps(s['result'])}" for s in trace["spans"] if s.get("kind") == "tool")
    r = chat(JUDGE_SYSTEM, f"Customer: {trace['question']}\nTool results: {tools}\nAnswer: {trace['answer']}",
             visitor, max_tokens=40)
    if r is None or not r["text"]:
        return {"verdict": None, "text": "", "tier": (r or {}).get("tier", "offline"),
                "label": (r or {}).get("label") or "gateway unreachable: only the rule judge is available"}
    head = r["text"].upper()
    verdict = "UNSUPPORTED" if head.startswith("UNSUPPORTED") else "SUPPORTED" if head.startswith("SUPPORTED") else None
    return {"verdict": verdict, "text": r["text"], "tier": r["tier"], "label": r["label"], "model": r["model"]}


def _numbers(text: str) -> set[str]:
    return {m.rstrip(".") for m in re.findall(r"\d+(?:\.\d+)?", text)}


def template(candidate: str, rows: list[dict], decision: str) -> dict:
    text = (f"Candidate {candidate} meets {sum(r['met'] for r in rows)} of {len(rows)} criteria; "
            f"the regression gate says {decision}. "
            + ("Unmet: " + "; ".join(r["criterion"] for r in rows if not r["met"]) + "."
               if not all(r["met"] for r in rows) else "All criteria are met."))
    return {"text": text, "source": "template", "tier": "offline", "label": "computed text; model summary loads next"}


def narrate(candidate: str, rows: list[dict], decision: str, visitor: str = "") -> dict:
    table = "\n".join(f"- {r['criterion']}: target {r['target']}; measured {r['measured']}; "
                      f"{'met' if r['met'] else 'NOT MET'}" for r in rows)
    base = template(candidate, rows, decision)
    allowed = _numbers(table) | _numbers(base["text"]) | _numbers(candidate) | {"1"}
    r = chat("You write a two-sentence summary for an engineering buyer. Use only numbers that appear in the table.",
             f"Candidate {candidate} versus baseline v1. Gate: {decision}.\n{table}", visitor, max_tokens=80)
    if r is None or not r["text"]:
        return {**base, "label": (r or {}).get("label") or "gateway unreachable: computed text only"}
    extra = _numbers(r["text"]) - allowed
    if extra:
        return {**base, "tier": r["tier"],
                "label": f"model text rejected (figures not in the computed table: {', '.join(sorted(extra))}); "
                         "showing the template"}
    return {"text": r["text"], "source": "model", "tier": r["tier"], "label": r["label"], "model": r.get("model", "")}
