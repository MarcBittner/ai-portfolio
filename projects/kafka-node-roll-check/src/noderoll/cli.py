"""The same check on your own machine or in a build: exit 0 for go, 1 for hold, 2 for input it cannot read."""
import argparse
import json
import sys
from pathlib import Path

from .explain import check, span
from .files import roll_files
from .model import LEVERS, Params
from .read import InputError, read
from .roll import Rehearsal


def _levers(text: str) -> frozenset[str]:
    names = {x.strip() for x in text.split(",") if x.strip()}
    if names - set(LEVERS):
        raise argparse.ArgumentTypeError(f"unknown safeguard {min(names - set(LEVERS))}, known: {', '.join(LEVERS)}")
    return frozenset(names)


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="noderoll", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    for name, about in (("check", "say whether the roll may go"), ("files", "write the files for a cleared roll")):
        s = sub.add_parser(name, help=about)
        s.add_argument("--plan", type=Path, required=True, help="terraform show -json")
        s.add_argument("--cluster", type=Path, required=True, help="kubectl get nodes,pv,pods,pvc,pdb -o json")
        s.add_argument("--topics", type=Path, required=True, help="kafka-topics.sh --describe")
        s.add_argument("--rates", type=Path, help="Prometheus answer, or lines of topic and MB/s")
        s.add_argument("--with", dest="levers", type=_levers, default=frozenset(), help="safeguards, with commas between")
        s.add_argument("--load", type=float, default=100, help="load during the roll, in percent of the rates")
        s.add_argument("--catchup", type=float, default=125, help="MB/s one broker can store")
        s.add_argument("--stop", type=float, default=45, help="seconds a broker takes to stop")
        s.add_argument("--start", type=float, default=105, help="seconds from stopped to Ready again")
    sub.choices["check"].add_argument("--summary", type=Path, help="append the result as Markdown to this file")
    sub.choices["check"].add_argument("--json", action="store_true", help="print the full result")
    sub.choices["files"].add_argument("--out", type=Path, required=True, help="folder to write to")
    return p


def _markdown(r: dict) -> str:
    lines = [f"## {r['verdict'].upper()}: {r['headline']}", ""]
    lines += [f"- {x['text']}" for x in r["reasons"]] + [f"- Note: {x}" for x in r["warnings"] + r["notes"]]
    hit = [t for t in r["topics"] if t["hit"]]
    if hit:
        lines += ["", "| Topic | Partitions refusing | Longest refusal |", "|---|---|---|"]
        for t in hit:
            longest = "until someone steps in" if t["longest_s"] is None else span(t["longest_s"])
            lines.append(f"| {t['topic']} | {t['hit']} of {t['partitions']} | {longest} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    a = _parser().parse_args(argv)
    try:
        texts = [p.read_text() if p else "" for p in (a.plan, a.cluster, a.topics, a.rates)]
        cluster = read(*texts)
    except (OSError, UnicodeDecodeError) as e:
        print(f"Cannot read a file: {e}", file=sys.stderr)
        return 2
    except InputError as e:
        for x in e.errors:
            print(f"{x['source']}: {x['message']}", file=sys.stderr)
        return 2
    if min(a.load, a.catchup, a.stop, a.start) <= 0:
        print("--load, --catchup, --stop and --start must be above zero", file=sys.stderr)
        return 2
    params = Params(stop_s=a.stop, start_s=a.start, catchup_mbps=a.catchup, load_pct=a.load)
    if a.command == "check":
        r = check(cluster, params, a.levers)
        text = _markdown(r)
        print(json.dumps(r, indent=1) if a.json else text)
        if a.summary:
            with a.summary.open("a") as f:
                f.write(text)
        return 1 if r["verdict"] == "hold" else 0
    if not cluster.moving or Rehearsal(cluster, params, a.levers).holds():
        print("No files: no broker moves, or the check says hold. Run noderoll check to see why.", file=sys.stderr)
        return 1
    for name, text in roll_files(cluster, params, a.levers).items():
        path = a.out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(0o755 if name.endswith(".sh") else 0o644)
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
