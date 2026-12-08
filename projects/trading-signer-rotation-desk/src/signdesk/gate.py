"""CI entry point: `python -m signdesk.gate infra` fails the job on any blocking finding."""
from __future__ import annotations

import sys
from pathlib import Path

from signdesk import scan


def run(root: Path) -> list[dict]:
    findings = []
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = str(p.relative_to(root))
            findings += scan.scan_file("workflow/" + rel if rel.startswith("ci/") else rel, p.read_text())
    return findings


if __name__ == "__main__":
    found = run(Path(sys.argv[1] if len(sys.argv) > 1 else "infra"))
    for f in found:
        print(f"{f['severity']}: {f['rule']} {f['path']}: {f['detail']}")
    raise SystemExit(any(f["severity"] == "block" for f in found))
