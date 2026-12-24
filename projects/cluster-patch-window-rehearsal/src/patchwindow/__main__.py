"""python -m patchwindow DUMP [--start 01:00 --end 04:00 ...]: exit 0 when every node fits, 1 when not, 2 on a bad dump."""

import argparse
import sys

from .advise import Request, rehearse
from .cluster import DumpError, read_dump, slim


def main():
    p = argparse.ArgumentParser(prog="patchwindow")
    p.add_argument("dump", type=argparse.FileType(), help="kubectl output, or - for standard input")
    p.add_argument("--start", default="01:00")
    p.add_argument("--end", default="04:00")
    p.add_argument("--patch-min", type=float, default=12)
    p.add_argument("--reserve-min", type=float, default=30)
    p.add_argument("--allow-pause-min", type=float, default=0, help="longest pause any service may have")
    a = p.parse_args()
    try:
        r = rehearse(slim(read_dump(a.dump.read())), Request(
            start=a.start, end=a.end, patch_min=a.patch_min, reserve_min=a.reserve_min, default_agreed=a.allow_pause_min))
    except ValueError as e:
        print(e if isinstance(e, DumpError) else f"Bad option: {e}", file=sys.stderr)
        return 2
    print(r["verdict"]["headline"], r["verdict"]["detail"])
    for x in r["problems"]:
        print(f"\n{x['object']} holds {', '.join(x['nodes'])}\n  {x['why']}")
        for f in x["fixes"]:
            print(f"  - {f['label']}. {f['check']} {f['then']}")
        if x["untried"]:
            print("  Time ran out before every change was tried here.")
    print(f"\n{r['runbook']}")
    return 0 if r["verdict"]["level"] == "go" else 1


if __name__ == "__main__":
    sys.exit(main())
