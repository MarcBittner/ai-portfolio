"""Reads the committed files of a change. The browser only ever gets excerpts of them."""

import copy
import functools
import json
import pathlib

CHANGES_DIR = pathlib.Path(__file__).resolve().parents[2] / "changes"

# The menu, in order. "live" has no files of its own: the code is that of closed-properly.
CHANGES = {
    "first-draft": ("First draft", "first-draft"),
    "closed-in-a-hurry": ("Closed in a hurry", "closed-in-a-hurry"),
    "closed-properly": ("Closed properly", "closed-properly"),
    "live": ("No change tonight: what is live?", "closed-properly"),
}


def _json(path):
    return json.loads(path.read_text(encoding="utf-8"))


@functools.cache
def _load(change):
    folder = CHANGES_DIR / CHANGES[change][1]
    return {
        "tf": _json(folder / "planned" / "terraform.json"),
        "bicep": _json(folder / "planned" / "bicep.json"),
        "services": _json(CHANGES_DIR / "services.json"),
        "yml": (folder / "azure-pipelines.yml").read_text(encoding="utf-8"),
        "live": _json(CHANGES_DIR / "live" / "answers.json") if change == "live" else None,
    }


def load(change):
    """A private copy, so that a caller may edit it."""
    return {"change": change, **copy.deepcopy(_load(change))}
