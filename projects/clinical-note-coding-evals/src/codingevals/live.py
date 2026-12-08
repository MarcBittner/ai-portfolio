"""Live path: the selected prompt version runs on one note through the shared gateway; code validates the reply."""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import llm
from .catalog import CODES
from .extract import extract, validate

PROMPTS = Path(__file__).parent / "prompts"
LIST = "\n".join(f"{c} {v['name']}" for c, v in CODES.items())


def system_prompt(version: str) -> str:
    return (PROMPTS / f"{version}.txt").read_text().strip()


def user_prompt(sentences: list[str]) -> str:
    return "Codes:\n" + LIST + "\n\nNote:\n" + "\n".join(f"{i + 1}. {s}" for i, s in enumerate(sentences))


def request_for(version: str, sentences: list[str]) -> dict:
    return {"messages": [{"role": "system", "content": system_prompt(version)},
                         {"role": "user", "content": user_prompt(sentences)}], "max_tokens": 60}


def parse(text: str, sentences: list[str]) -> tuple[list[dict], list[str]]:
    pairs: list[tuple[str, int]] = []
    try:
        m = re.search(r"\{.*\}", text, re.S)
        for item in json.loads(m.group(0)).get("codes", []) if m else []:
            pairs.append((str(item[0]), int(item[1])))
    except (ValueError, TypeError, IndexError, AttributeError):
        pairs = []
    if not pairs:
        pairs = [(c, int(n)) for c, n in re.findall(r"(D\d{4})[^\dD]{1,24}?(\d+)", text)]
    kept, rejected, seen = [], [], set()
    for code, n in pairs:
        if code not in CODES:
            rejected.append(f"{code}: not a code in the list")
        elif not 1 <= n <= len(sentences):
            rejected.append(f"{code}: sentence {n} does not exist")
        elif code not in seen:
            seen.add(code)
            kept.append({"code": code, "sentence_idx": n - 1, "sentence": sentences[n - 1]})
    return kept, rejected


def run(version: str, sentences: list[str], visitor: str = "") -> dict:
    req = request_for(version, sentences)
    try:
        reply = llm.chat(req["messages"][0]["content"], req["messages"][1]["content"], visitor, max_tokens=req["max_tokens"])
    except llm.LimitReached:
        return {"limited": True, "gateway": llm.enabled(), "codes": None, "held": [], "rejected": [], "source": "limit reached"}
    if reply is None:
        out = extract(sentences, version)
        return {"limited": False, "gateway": llm.enabled(), "codes": out["codes"], "held": out["held"], "rejected": [],
                "model_answered": False, "source": llm.source_label(None), "raw": ""}
    kept, rejected = parse(reply.text, sentences)
    codes, held = validate(kept)
    return {"limited": False, "gateway": True, "codes": codes, "held": held, "rejected": rejected, "model_answered": True,
            "source": llm.source_label(reply), "tier": reply.tier, "raw": reply.text[:400]}
