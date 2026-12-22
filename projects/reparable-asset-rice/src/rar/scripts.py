import os
from pathlib import Path

ROOT = Path(os.environ.get("RAR_ROOT", Path(__file__).resolve().parents[2]))
AS_OF = "2026-06-30"


def statements(name):
    """SQL*Plus style: a line holding only "/" ends a statement."""
    text = (ROOT / "db" / name).read_text()
    out, buf = [], []
    for line in text.splitlines():
        if line.strip() == "/":
            out.append("\n".join(buf).strip())
            buf = []
        else:
            buf.append(line)
    return [s for s in out if s]
