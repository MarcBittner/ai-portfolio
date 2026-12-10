"""A model writes the variance memo; code rejects any figure that is not in the computed facts."""
from __future__ import annotations

import re

from . import llm
from .agent import Version, money, run
from .books import BY_ID

SYSTEM = ("You write short variance memos for accountants. Use only the figures given, copied exactly. "
          "Do not compute new numbers or percentages. At most 3 sentences, no heading.")
NUMBER = re.compile(r"\$?\d[\d,]*(?:\.\d+)?%?")


def facts() -> list[str]:
    task = BY_ID["memo-variance"]
    rows = [f"{label}: {money(c)} [{i}]" for i, (label, c) in task.trial_balance.items()]
    return rows + [f"{f['label']}: {money(f['cents'])} [{'-'.join(f['sources'])}]" for f in run(task, Version())["figures"]]


def _norm(token: str) -> str:
    t = token.replace("$", "").replace(",", "")
    return t[:-3] if t.endswith(".00") else t


def unsourced(text: str, allowed_lines: list[str]) -> list[str]:
    allowed = {_norm(n) for line in allowed_lines for n in NUMBER.findall(line.split(" [")[0].split(": ")[1])}
    body = re.sub(r"\[[^\]]*\]|\b(February|March) \d{4}\b|\bV\d\b", " ", text)
    return [n for n in NUMBER.findall(body) if _norm(n.rstrip(",")) not in allowed]


def template() -> str:
    task = BY_ID["memo-variance"]
    v = {k: c for k, (_, c) in task.trial_balance.items()}
    return (f"Revenue rose by {money(v['V2'] - v['V1'])}, from {money(v['V1'])} in February to {money(v['V2'])} in March [V1, V2]. "
            f"Contractor costs rose by {money(v['V4'] - v['V3'])}, from {money(v['V3'])} to {money(v['V4'])} [V3, V4].")


def draft(visitor: str = "") -> dict:
    lines = facts()
    reply = llm.chat(SYSTEM, "Figures:\n" + "\n".join(lines), visitor, max_tokens=140)
    if reply is None:
        return {"memo": template(), "source": llm.source_label(None), "model_text": None, "rejected": [], "facts": lines}
    bad = unsourced(reply.text, lines)
    return {"memo": template() if bad else reply.text, "source": llm.source_label(reply, bool(bad)),
            "model_text": reply.text, "rejected": bad, "facts": lines}
