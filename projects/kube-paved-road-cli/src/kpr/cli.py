"""kpr: the paved road from a terminal. Exit 2 means a guardrail blocked the service."""
import argparse
import json
import pathlib
import sys

from kpr import core, evaluate, memo
from kpr.samples import SAMPLES


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="kpr", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sc = sub.add_parser("scaffold", help="plain-English request -> checked files")
    sc.add_argument("request", nargs="?", help="the request text")
    sc.add_argument("--sample", choices=[s["id"] for s in SAMPLES])
    sc.add_argument("--fix", action="store_true", help="apply platform defaults")
    sc.add_argument("--model", action="store_true", help="let the model read gaps and draft the memo (needs LLM_GATEWAY_URL)")
    sc.add_argument("-o", "--out", help="write the files here")
    ev = sub.add_parser("eval", help="score the guardrails")
    ev.add_argument("--check", action="store_true")
    a = p.parse_args(argv)

    if a.cmd == "eval":
        r = evaluate.run()
        print(json.dumps(r, indent=2))
        return 0 if r["passed"] or not a.check else 1

    text = next((s["text"] for s in SAMPLES if s["id"] == a.sample), a.request)
    if not text:
        p.error("give a request or --sample")
    r = core.plan(text, a.fix, a.model)
    s = r["spec"]
    print(f"{s.name} (team {s.team}, {s.availability}%, {r['cost']['replicas']} replicas): ${r['cost']['total']:,}/month")
    for f in r["findings"]:
        print(f"  BLOCK {f['rule']}: {f['message']}" + ("  [--fix]" if f["auto"] else ""))
    m = memo.write(s, a.model)
    print(f"\nmemo ({m['source']}, {m['verify']['reason']}):\n  {m['text']}")
    if r["findings"]:
        print("\nblocked: no files written")
        return 2
    if a.out:
        out = pathlib.Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        for name, body in r["files"].items():
            (out / name).write_text(body)
        print(f"\nwrote {len(r['files'])} files to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
