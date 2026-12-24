"""ATT&CK Enterprise ids, names and tactics. The notice in the data file must stay with the data."""

import json
from pathlib import Path

_DATA = json.loads((Path(__file__).parent / "data" / "attack.json").read_text(encoding="utf-8"))
NOTICE: str = _DATA["notice"]
VERSION: str = _DATA["version"].split(".")[0]
TECHNIQUES: dict[str, list] = _DATA["techniques"]
FORMER: dict[str, list[str]] = _DATA["former_names"]
RETIRED: dict[str, list[str]] = _DATA["retired"]
TACTICS = sorted({t.replace("-", " ") for _, tactics in TECHNIQUES.values() for t in tactics})


def names_of(tid: str) -> list[str]:
    """Current name, former names, and the `Parent: Child` form."""
    if tid in RETIRED:
        return [RETIRED[tid][0].lower()]
    if tid not in TECHNIQUES:
        return []
    own = [TECHNIQUES[tid][0], *FORMER.get(tid, [])]
    parent = TECHNIQUES[tid[:5]][0] if "." in tid else ""
    return [n.lower() for n in own + ([f"{parent}: {n}" for n in own] if parent else [])]


NAMES: dict[str, str] = {n: t for t in (*RETIRED, *TECHNIQUES) for n in names_of(t)}
