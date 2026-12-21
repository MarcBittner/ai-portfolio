#!/usr/bin/env python3
"""Write build-info.json from the image-build pytest run (read by /api/v1/standards)."""
import json
import platform
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path


def main(junit_path: str, out_path: str) -> int:
    root = ET.parse(junit_path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    tests = sum(int(s.get("tests", 0)) for s in suites)
    failures = sum(int(s.get("failures", 0)) + int(s.get("errors", 0)) for s in suites)
    skipped = sum(int(s.get("skipped", 0)) for s in suites)
    info = {
        "python": platform.python_version(),
        "tests_passed": tests - failures - skipped,
        "tests_failed": failures,
        "ruff": "pass" if failures == 0 else "fail",
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }
    Path(out_path).write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8")
    print(f"build-info: {info}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
