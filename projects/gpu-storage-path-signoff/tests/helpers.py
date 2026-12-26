import re
from pathlib import Path

import pathdesk

SAMPLES = Path(pathdesk.__file__).parent / "samples"
DESIGN = (SAMPLES / "design.yaml").read_text()


def run(n):
    return (SAMPLES / f"run{n}.txt").read_text()


def without(capture, head):
    """The capture with every section whose command starts with head taken out."""
    parts = re.split(r"(?m)^(?=##> )", capture)
    return "".join(p for p in parts if not p.startswith(f"##> {head}"))
