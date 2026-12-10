"""Plain-English explanation of one number. The model writes it; code rejects any draft that
states a dollar or percent figure the math did not produce."""

import json
import os
import re
import urllib.error
import urllib.request

NUM = re.compile(r"\$[\d,]+(?:\.\d+)?|\d+(?:\.\d+)?%")


def available() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 110) -> dict | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(  # noqa: S310 - operator-set gateway URL
            req, timeout=float(os.environ.get("LLM_TIMEOUT", "45"))
        ) as resp:
            d = json.loads(resp.read().decode())
        if d.get("x_tier", "unknown") == "offline":
            return None
        return {"text": (d["choices"][0]["message"]["content"] or "").strip(),
                "tier": d.get("x_tier", ""), "label": d.get("x_label") or d.get("model", "")}
    except (urllib.error.URLError, OSError, KeyError, IndexError, ValueError, TimeoutError):
        return None


def _norm(tok: str) -> str:
    return f'{float(tok.replace(",", "").replace("$", "").rstrip("%")):.2f}'


def allowed_figures(m: dict) -> set[str]:
    figs = set()
    for s in [m["value"], m["formula"], *m["inputs"].values()]:
        figs.update(_norm(t) for t in NUM.findall(s))
    return figs


def check(m: dict, text: str) -> list[dict]:
    allowed = allowed_figures(m)
    found = NUM.findall(text)
    bad = [t for t in found if _norm(t) not in allowed]
    return [
        {"check": "states the number being explained", "ok": _norm(NUM.findall(m["value"])[0]) in {_norm(t) for t in found}},
        {"check": "every figure comes from the math", "ok": not bad,
         "detail": ("not from the math: " + ", ".join(bad)) if bad else ""},
        {"check": "short (under 70 words)", "ok": 0 < len(text.split()) < 70},
    ]


def template(m: dict) -> str:
    parts = ", ".join(f"{k} {v}" for k, v in m["inputs"].items())
    return f"{m['label']} is {m['value']}. It is {m['formula']}, using {parts}."


def explain(m: dict, use_model: bool, visitor: str = "") -> dict:
    if use_model and available():
        system = ("You explain one cloud-cost number to a finance reader in at most two short sentences. "
                  "Use only the figures given. Do not invent numbers.")
        prompt = (f"Number: {m['label']} = {m['value']}\nFormula: {m['formula']}\n"
                  + "\n".join(f"{k}: {v}" for k, v in m["inputs"].items()))
        reply = chat(system, prompt, visitor)
        if reply:
            checks = check(m, reply["text"])
            if all(c["ok"] for c in checks):
                return {"text": reply["text"], "source": "model", "tier": reply["tier"],
                        "label": reply["label"], "checks": checks, "note": ""}
            return {"text": template(m), "source": "template", "tier": reply["tier"], "label": reply["label"],
                    "checks": checks, "rejected": reply["text"],
                    "note": "The model's draft failed a check, so the built-in explanation is shown."}
        note = "The model gateway did not answer; the built-in explanation is shown."
    elif use_model:
        note = "No model gateway is configured; the built-in explanation is shown."
    else:
        note = "Model off; the built-in explanation is shown."
    return {"text": template(m), "source": "template", "tier": "-", "label": "built-in",
            "checks": check(m, template(m)), "note": note}
