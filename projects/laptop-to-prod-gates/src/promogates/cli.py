"""promogates check <service dir> --to prod. Exit 0 pass, 1 gates failed, 2 unreadable input."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import engine
from .samples import SAMPLES

NAMES = ("service.yaml", ".python-version", "Dockerfile", "ci.yaml", "requirements.txt", ".env.example",
         *(f"helm/values-{e}.yaml" for e in engine.ENVS))


def load(root: Path) -> dict[str, str]:
    return {n: (root / n).read_text() for n in NAMES if (root / n).is_file()}


def report(result: dict) -> str:
    lines = [f"{result['service']} -> {result['target']}"]
    for gate in result["gates"]:
        lines.append(f"  {'PASS' if gate['passed'] else 'FAIL'}  {gate['id']}")
        lines += [f"        {f['file']}:{f['line']}  {f['problem']}\n        fix: {f['fix']}" for f in gate["findings"]]
    lines.append(f"{'PASSED' if result['passed'] else 'BLOCKED'}  verdict {result['verdict_id']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="promogates")
    sub = parser.add_subparsers(dest="cmd", required=True)
    check = sub.add_parser("check", help="run the gates on a service directory")
    check.add_argument("path", type=Path)
    check.add_argument("--to", choices=engine.ENVS, default="prod")
    init = sub.add_parser("sample", help="write a sample service to a directory")
    init.add_argument("name", choices=sorted(SAMPLES))
    init.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    if args.cmd == "sample":
        for name, text in SAMPLES[args.name][1]().items():
            (args.path / name).parent.mkdir(parents=True, exist_ok=True)
            (args.path / name).write_text(text)
        print(f"wrote {args.name} to {args.path}")
        return 0
    try:
        result = engine.run(load(args.path), args.to)
    except (engine.BadFile, OSError, UnicodeDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(report(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
