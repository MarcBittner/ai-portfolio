"""The Skill's files, as Claude Code loads them."""

import os
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(os.environ.get("SKILL_PLUGIN_DIR") or Path(__file__).resolve().parents[2] / "plugin")
FOLDER = PLUGIN / "skills" / "spare-parts-desk"
SCRIPT = FOLDER / "scripts" / "pick_part.py"


def text() -> str:
    return (FOLDER / "SKILL.md").read_text()


def pick(serial: str, rows: list[dict]) -> tuple[str, str]:
    """Run the Skill's own script on the rows a search returned. Returns its arguments and what it printed."""
    args = [serial] + [
        ",".join([r["part_number"], r["serial_from"], r["serial_to"] or "-", r["replaced_by"] or "-"]) for r in rows
    ]
    command = [sys.executable, "-I", str(SCRIPT), *args]
    done = subprocess.run(command, check=False, capture_output=True, text=True, timeout=5)
    return " ".join(["python3 scripts/pick_part.py", *args]), done.stdout.strip()
