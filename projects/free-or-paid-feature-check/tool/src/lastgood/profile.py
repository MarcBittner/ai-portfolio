"""One pass over a file. Each part that is installed collects what it needs."""

import importlib
import importlib.util
import os

from lastgood.read import rows

PARTS = ("columns", "kinds", "counts", "doubles", "teamrules")


def part(name):
    """The module for one part of the tool, or None when this copy does not have it."""
    full = f"lastgood.{name}"
    return importlib.import_module(full) if importlib.util.find_spec(full) else None


def profile(path, mark=None, delimiter=",", rules=None):
    """Summarise a file. `mark` is the row count of the earlier file, used to prove a rename."""
    source = rows(path, delimiter)
    header = next(source)
    width = len(header)
    parts = [m.Part(header, mark=mark, rules=rules) for m in map(part, PARTS) if m]
    count = ragged = 0
    for count, row in enumerate(source, 1):
        if len(row) != width:
            ragged += 1
            row = (row + [""] * width)[:width]
        for p in parts:
            p.row(count, row)
    result = {
        "format": 1,
        "file": os.path.basename(path),
        "rows": count,
        "ragged": ragged,
        "columns": [{"name": n} for n in header],
    }
    for p in parts:
        p.finish(result)
    return result
