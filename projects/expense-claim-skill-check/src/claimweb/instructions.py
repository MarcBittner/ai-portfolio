"""Where the three versions of the instructions lie."""

from pathlib import Path

from claimserver.core import RULE_IDS

ROOT = Path(__file__).resolve().parents[2]

NAME = "checking-expense-claims"
WAYS = {"one-file": "All rules in one file",
        "chapters": "A short file that opens the chapter it needs",
        "chapters-and-program": "The same, and a small program does the sums"}
__all__ = ["NAME", "ROOT", "RULE_IDS", "WAYS", "skill_dir", "text_of_all"]


def skill_dir(way):
    if way == "chapters-and-program":
        return ROOT / "plugin" / "skills" / NAME
    return ROOT / "versions" / way / NAME


def text_of_all(way):
    folder = skill_dir(way)
    return "\n".join(p.read_text() for p in [folder / "SKILL.md", *sorted((folder / "references").glob("*.md"))])
