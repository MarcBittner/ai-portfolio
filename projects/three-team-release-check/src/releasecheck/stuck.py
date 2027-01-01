"""A case that keeps failing while every change touched something else: a place to offer help."""
import re
from functools import cache
from itertools import pairwise

from .clients import Client
from .logs import load
from .paths import DATA
from .rule import RUNS

IN_A_ROW = 4


@cache
def sections(version: str) -> dict[str, str]:
    text = (DATA / "prompts" / f"{version}.md").read_text()
    return {head.strip(): body.strip() for head, body in re.findall(r"^## ([^\n]+)\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)}


def changed_between(versions: tuple[str, ...]) -> list[str]:
    changed: dict[str, None] = {}  # a set that keeps its order
    for before, after in pairwise(versions):
        old, new = sections(before), sections(after)
        changed.update({h: None for h in [*old, *new] if old.get(h) != new.get(h)})
    return list(changed)


def stuck_cases(client: Client) -> dict | None:
    if len(client.versions) < IN_A_ROW:
        return None
    versions = client.versions[-IN_A_ROW:]
    logs = [load(v) for v in versions]
    changed = changed_between(versions)
    half = RUNS // 2 + 1
    found = [
        case for case, kind in logs[-1].kinds.items()
        if all(sum(log.marks[case]["pass"]) < half for log in logs) and client.section.get(kind) not in changed
    ]
    if not found:
        return None
    found.sort(key=lambda c: int(c[1:]))
    return {"case": found[0], "more": len(found) - 1, "changed": changed, "runs": IN_A_ROW}
