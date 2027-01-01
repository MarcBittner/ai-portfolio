import copy
import json
import pathlib

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
DEMO = {c["id"]: c for c in json.loads((DATA / "demo.json").read_text())}


def answer(**values):
    """An AI answer in the fixed shape; each value is (value, words)."""
    base = {"about": "dispute", "language": "en", "problem": ("not_recognized", "no idea what that is"),
            "shop": ("ZLTK MARKETPLACE", "ZLTK MARKETPLACE"), "amount": ("84.20", "$84.20"),
            "date": ("not said", ""), "card": ("not said", ""), "shared_card": ("not said", ""),
            "writer": ("member", "")}
    base.update(values)
    return {k: v if isinstance(v, str) else {"value": v[0], "words": v[1]} for k, v in base.items()}


def case(**changes):
    c = copy.deepcopy(DEMO["as_came"])
    c.update(changes)
    return c
