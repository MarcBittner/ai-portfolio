"""Combine the single-fix templates that CDK produced into the template for any set of fixes."""

import copy
import json
from functools import cache
from pathlib import Path

DIR = Path(__file__).parent / "templates"
GONE = object()


@cache
def _load(name: str) -> dict:
    return json.loads((DIR / f"{name}.json").read_text())


def _apply(target: dict, base: dict, changed: dict) -> None:
    for key in base.keys() | changed.keys():
        if key not in changed:
            target.pop(key, None)
        elif key not in base:
            target[key] = copy.deepcopy(changed[key])
        elif base[key] != changed[key]:
            if isinstance(base[key], dict) and isinstance(changed[key], dict) and key in target:
                _apply(target[key], base[key], changed[key])
            else:
                target[key] = copy.deepcopy(changed[key])


def template(fixes: list[str]) -> dict:
    base = _load("base")
    out = copy.deepcopy(base)
    for name in sorted(set(fixes)):
        _apply(out, base, _load(name))
    return out
