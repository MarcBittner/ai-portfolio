"""Rehearse the windows in a folder of configs, for a pipeline: python -m backuppath <folder>. Exit code 1 on a no-go."""

from __future__ import annotations

import sys
from pathlib import Path

from .model import InputError
from .network import load, show_clock
from .plan import Rehearsal, headline, judge_all


def main(argv: list[str]) -> int:
    if len(argv) != 1 or not Path(argv[0]).is_dir():
        print("usage: python -m backuppath <folder with configs, cabling.yaml, services.yaml and windows.yaml>")
        return 2
    try:
        files = {f.name: f.read_text() for f in sorted(Path(argv[0]).iterdir()) if f.is_file() and f.name[0] != "."}
        net = load(files)
        r = Rehearsal(net)
        verdicts = judge_all(r)
    except (InputError, UnicodeDecodeError) as e:
        print(f"error: {e}")
        return 2
    for v in verdicts:
        print(f"{v.status.upper():5} {show_clock(v.window.start)} {', '.join(v.window.down)}: {headline(v, net)}")
        for view in v.views:
            for name in view.broken:
                f = r.results(view.down)[name].failure
                where = f" ({f.file}:{f.line})" if f and f.file and f.line else ""
                print(f"      {name}: {f.text if f else 'gets through, but must stay blocked'}{where}")
    return 1 if any(v.status == "nogo" for v in verdicts) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
