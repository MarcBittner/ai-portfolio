"""The recorded replies: which one belongs to a replaced text, and whether it may be shown."""

import json
import re
from functools import lru_cache
from importlib.resources import files

from .mask import Checked, restore

_TAG = re.compile(r"<[A-Z][A-Z ]*\d+>")
PLAIN = "Thank you for your message. A person on the support desk will read it and write back to you."


@lru_cache(maxsize=1)
def recorded() -> dict[str, str]:
    """Replaced mail text -> reply. Keyed by the exact text, so an edited mail gets no stale reply."""
    data = files("mailmask").joinpath("data")
    out = {}
    for sample in json.loads(data.joinpath("samples.json").read_text(encoding="utf-8")):
        prompt = data.joinpath(f"prompts/{sample['id']}.txt").read_text(encoding="utf-8")
        instructions = data.joinpath("prompts/instructions.txt").read_text(encoding="utf-8")
        mail = prompt.removeprefix(instructions + "\n").removesuffix("\n")
        out[mail] = data.joinpath(f"replies/{sample['id']}.txt").read_text(encoding="utf-8").strip()
    return out


def problems(reply: str, tags: dict[str, str]) -> list[str]:
    found = [] if reply.strip() else ["the reply is empty"]
    found += [f"the reply uses {t}, which is not in the mail" for t in _TAG.findall(reply) if t not in tags]
    if "<" in _TAG.sub("", reply):
        found.append("the reply holds a broken tag")
    return found


def answer(got: Checked) -> dict | None:
    """None when there is nothing to show: the mail is held, or no reply was recorded for this text."""
    reply = recorded().get(got.masked)
    if got.status != "ready" or reply is None:
        return None
    source = "recorded"
    if problems(reply, got.tags):
        reply, source = PLAIN, "rule"
    parts, last = [], 0
    for m in _TAG.finditer(reply):
        parts.append({"kind": "text", "text": reply[last : m.start()]})
        parts.append({"kind": "name", "text": got.tags[m.group()], "tag": m.group()})
        last = m.end()
    parts.append({"kind": "text", "text": reply[last:]})
    return {"source": source, "text": restore(reply, got.tags), "parts": parts}
