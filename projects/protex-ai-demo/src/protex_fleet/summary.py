"""Incident summary: text only. It never feeds back into the gate."""

from __future__ import annotations

import concurrent.futures
import json
import os
import urllib.request

SYSTEM = (
    "You write a five-sentence incident summary for an on-call engineer. "
    "Use only the facts given. Do not invent numbers."
)


def template(state: dict) -> str:
    ev = state["evidence"]
    rb = state["rollback"]
    slow = ev["traces"][1]
    fast = ev["traces"][0]
    infer_new = next(s["ms"] for s in slow["spans"] if s["name"] == "infer")
    infer_old = next(s["ms"] for s in fast["spans"] if s["name"] == "infer")
    return (
        f"Release {state['release']} was halted at {ev['ring']} by the burn-rate gate: burn {ev['burn']:.2f}x "
        f"against a {ev['threshold']:.1f}x threshold, with {ev['budget_burned_pct']:.1f}% of the 7-day error "
        f"budget burned during the bake. The regression is isolated to {ev['worst_group']} sites "
        f"({', '.join(ev['affected_sites'])}): the infer span took {infer_new} ms against {infer_old} ms on "
        f"{rb['to']}. {len(rb['reverted_sites'])} sites were rolled back to {rb['to']} and burn returned to "
        f"{rb['post_burn']:.2f}x. Ring 3 never started. Next step: hold {state['release']} until the "
        f"{ev['worst_group']} inference path is fixed."
    )


def _ask_gateway(url: str, state: dict, timeout: float) -> str:
    facts = template(state)
    req = urllib.request.Request(
        url.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(
            {
                "messages": [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": facts},
                ],
                "max_tokens": 220,
            }
        ).encode(),
        headers={"content-type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    return data["choices"][0]["message"]["content"].strip()[:1200]


def summarize(state: dict) -> dict:
    url = os.environ.get("LLM_GATEWAY_URL", "")
    timeout = float(os.environ.get("PROTEX_SUMMARY_TIMEOUT", "6"))
    base = template(state)
    if url:
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        try:
            text = pool.submit(_ask_gateway, url, state, timeout).result(timeout=timeout + 1)
            if text:
                return {"text": text, "source": "model", "label": "Written by a model through the LLM gateway; the halt was decided by code."}
        except Exception:
            pass
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        return {"text": base, "source": "template", "label": "Template text (the model did not answer in time); the halt was decided by code."}
    return {"text": base, "source": "template", "label": "Template text (no model configured); the halt was decided by code."}
