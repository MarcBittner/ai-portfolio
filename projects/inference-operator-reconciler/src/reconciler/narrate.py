"""Model-written incident summary, rejected when it states a number the code did not compute."""

from __future__ import annotations

import re

from . import llm

SYSTEM = ("You are an SRE writing a two-sentence incident note for an engineer. Use only the facts given. "
          "Name the cause and the recommended fix. Plain text, under 40 words. Do not invent numbers.")


def facts_text(spec: dict, d: dict) -> tuple[str, set[str]]:
    opt = d["options"][0] if d["options"] else None
    lines = [f"service {spec['name']}, model {spec['model']}, tenant {spec['tenant']}", f"cause: {d['cause']}", *d["evidence"][:2]]
    if opt:
        lines.append(f"recommended fix: set {opt['patch']} giving {opt['gpus']} GPUs on {opt['gpu_type']}, {opt['kv_tokens']} KV tokens")
    text = "\n".join(lines)
    nums = set(re.findall(r"\d[\d,]*\.?\d*", text.replace(",", "")))
    return text, nums


def fallback(spec: dict, d: dict) -> str:
    opt = d["options"][0] if d["options"] else None
    base = f"{spec['name']}: {d['cause'].replace('_', ' ')}."
    return base + (f" Recommended: apply {opt['patch']} ({opt['gpus']} GPUs on {opt['gpu_type']})." if opt else " No spec change needed.")


def tidy(text: str) -> str:
    t = re.sub(r"[#*`]+", "", text).strip()
    if t and t[-1] not in ".!?" and "." in t:
        t = t[: t.rfind(".") + 1]
    return t


def check(text: str, nums: set[str]) -> str:
    stray = [n for n in re.findall(r"\d[\d,]*\.?\d*", text) if n.replace(",", "").rstrip(".") not in nums]
    return f"states number(s) the code did not compute: {', '.join(stray[:3])}" if stray else ""


def narrate(spec: dict, d: dict, visitor: str = "", timeout: float = 45) -> dict:
    facts, nums = facts_text(spec, d)
    ans = llm.chat(SYSTEM, facts, visitor=visitor, max_tokens=60, timeout=timeout)
    text = tidy(ans.text)
    why = ans.error or ("" if text else "empty answer") or check(text, nums)
    return dict(text=text if not why else fallback(spec, d), from_model=not why, tier=ans.tier, label=ans.label, model=ans.model,
                latency_ms=ans.latency_ms, rejected=why, facts=facts)
