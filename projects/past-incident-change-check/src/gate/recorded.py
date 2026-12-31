"""Turn the recorded answers of the model into plain diffs. Run as `python -m gate.recorded`."""

import re
import tempfile
from pathlib import Path

from .history import git

ROOT = Path(__file__).resolve().parents[2]


def files_in(answer):
    """The files an answer gives after `=== path` lines, without the code fences around them."""
    found = {}
    path = None
    for line in answer.splitlines():
        marker = re.fullmatch(r"=== (\S+)", line)
        if marker:
            path = marker.group(1)
            found[path] = []
        elif line.startswith("```"):
            if path and found[path]:
                path = None
        elif path:
            found[path].append(line)
    return {name: "\n".join(lines).rstrip("\n") + "\n" for name, lines in found.items()}


def diff_for(answer, head_tree):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        git("clone", "-q", str(head_tree), str(work))
        for name, text in files_in(answer).items():
            target = (work / name).resolve()
            if not target.is_relative_to(work.resolve()):
                raise ValueError(f"path outside the shop: {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        git("-C", str(work), "add", "-A")
        return git("-C", str(work), "diff", "--cached", "--no-renames")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "shop"
        git("clone", "-q", str(ROOT / "history" / "shop.bundle"), str(repo))
        for folder in sorted((ROOT / "changes").iterdir()):
            diff = diff_for((folder / "answer.md").read_text(), repo)
            (folder / "change.diff").write_text(diff)
            print(folder.name, len(diff.splitlines()), "lines")


if __name__ == "__main__":
    main()
