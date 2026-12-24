"""python -m falsepass workspace.json [--build 4.2.1] [--junit results.xml]

Exit code 0: every requirement has good evidence. 1: at least one has not. 2: the file cannot be used.
"""
import argparse
import json
import sys
from pathlib import Path

from .export import junit_xml
from .judge import LABELS, judge
from .module import TooMuchWork
from .workspace import load


def main() -> int:
    p = argparse.ArgumentParser(prog="falsepass", description="Checks whether passing tests prove their requirements.")
    p.add_argument("workspace", type=Path)
    p.add_argument("--build")
    p.add_argument("--junit", type=Path)
    a = p.parse_args()
    try:
        data = json.loads(a.workspace.read_text())
        if a.build and isinstance(data, dict):
            data["build"] = a.build
        result = judge(load(data))
    except (OSError, ValueError, TooMuchWork) as e:
        print(f"{a.workspace}: {e}", file=sys.stderr)
        return 2
    for r in result["requirements"]:
        print(f"{r['id']:<12} {LABELS[r['verdict']]:<20} {r['caught']} of {r['tried']}  {r['reason']}")
    s = result["summary"]
    print(f"\nBuild {result['build']}: {s['passing']} of {s['tests']} tests pass, "
          f"{s['good']} of {s['requirements']} requirements have good evidence.")
    if a.junit:
        a.junit.write_text(junit_xml(result))
    return 0 if s["good"] == s["requirements"] else 1


if __name__ == "__main__":
    sys.exit(main())
