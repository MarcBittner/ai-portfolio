"""`answer-replay check` for a release pipeline, plus the evaluation and the timing run."""
import argparse
import json
import sys
from pathlib import Path

from .library import BadMap, read_answers, read_map
from .models import VERDICTS

DEFAULT_FAIL = "wrong-result,not-possible"


def verdicts(text: str) -> set[str]:
    chosen = {v.strip() for v in text.split(",") if v.strip()}
    if unknown := chosen - set(VERDICTS):
        raise argparse.ArgumentTypeError(f"unknown verdict {', '.join(sorted(unknown))}; use {', '.join(VERDICTS)}")
    return chosen


def check_command(args: argparse.Namespace) -> int:
    from .check import check, failing
    try:
        new = read_map(args.map.read_bytes(), str(args.map))
        old = read_map(args.old_map.read_bytes(), str(args.old_map)) if args.old_map else None
        answers, problems = read_answers(args.answers)
    except (OSError, BadMap) as e:
        print(f"answer-replay: {e}", file=sys.stderr)
        return 2
    report = check(new, answers, old, args.limit)
    report["could_not_read"], report["failed"] = problems, failing(report, args.fail_on)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.report:
        args.report.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    for p in problems:
        print(f"could not read {p}", file=sys.stderr)
    print(f"{len(answers)} answers on build {new.build}: {len(report['failed'])} stop this release"
          + (f" ({', '.join(report['failed'])})" if report["failed"] else ""), file=sys.stderr)
    # An answer nobody could read was not checked, so the run must not look clean.
    return 1 if report["failed"] else 2 if problems or not answers else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="answer-replay", description="Carry out written support answers on an app build.")
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("check", help="exit 1 when an answer has one of the listed verdicts, 2 when input is unreadable")
    c.add_argument("--map", type=Path, required=True)
    c.add_argument("--answers", type=Path, required=True, help="a folder of Markdown files, or one file")
    c.add_argument("--old-map", type=Path, help="also give each verdict on the build before")
    c.add_argument("--fail-on", type=verdicts, default=verdicts(DEFAULT_FAIL))
    c.add_argument("--report", type=Path, help="write the JSON report here instead of printing it")
    c.add_argument("--limit", type=int, default=20_000, help="states one search may visit")
    e = sub.add_parser("eval", help="ask the 60 labelled questions")
    e.add_argument("--tune", action="store_true", help="try a grid of settings on the first 30 questions")
    e.add_argument("--with-model", action="store_true", help="let the model at MODEL_GATEWAY_URL pick the answer")
    b = sub.add_parser("bench", help="time the sample library and a generated one")
    b.add_argument("--answers", type=int, default=5000)
    b.add_argument("--write", type=Path)
    args = p.parse_args(argv)
    if args.command == "check":
        return check_command(args)
    if args.command == "eval":
        from . import llm
        from .evaluate import evaluate, tune
        chat = llm.configured() if args.with_model else None
        if args.with_model and chat is None:
            print("answer-replay: set MODEL_GATEWAY_URL first", file=sys.stderr)
            return 2
        print(json.dumps(tune()[:10] if args.tune else evaluate(chat), indent=2, ensure_ascii=False))
        return 0
    from .check import bench
    text = json.dumps(bench(args.answers), indent=2)
    if args.write:
        args.write.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
