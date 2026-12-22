"""`python -m platreview` serves the app; `python -m platreview check FILE...` gates a pipeline run."""

import os
import sys
from pathlib import Path

from .estate import InputError
from .review import gate


def check(paths: list[str]) -> int:
    failed = 0
    for path in paths:
        kind = "pipeline" if path.endswith((".yml", ".yaml")) else "plan"
        try:
            result = gate(kind, Path(path).read_text(), {})
        except (OSError, InputError) as exc:
            print(f"{path}: could not check: {exc}", file=sys.stderr)
            return 2
        for level, rows in (("error", result["blocking"]), ("warning", result["warnings"])):
            for row in rows:
                for gap in row["gaps"]:
                    print(f"##vso[task.logissue type={level}]{row['id']} {gap['subject']}: {gap['evidence']}")
        print(f"{path}: {'BLOCKED' if result['blocked'] else 'passed'} ({result['checked']} standards checked)")
        failed = max(failed, int(result["blocked"]))
    return failed


def main(argv: list[str]) -> int:
    if argv[:1] == ["check"] and argv[1:]:
        return check(argv[1:])
    if argv:
        print("usage: python -m platreview [check FILE...]", file=sys.stderr)
        return 2
    import uvicorn

    uvicorn.run("platreview.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
