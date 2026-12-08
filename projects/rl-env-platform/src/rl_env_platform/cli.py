"""rlenv gate --domain gridworld --reference tuned --candidate regressed
Runs both presets offline, applies the gate, exits 1 when a slice regresses."""
from __future__ import annotations

import argparse
import json
import sys

from . import analysis
from .jobs import Platform


def run_preset(p: Platform, domain: str, preset: str, seed: int) -> dict:
    jid = p.submit({"domain": domain, "preset": preset, "seed": seed})
    p.execute(jid)
    job = p.reg.get_job(jid)
    if job["state"] != "succeeded":
        raise SystemExit(f"job {jid} {job['state']}: {job['error']}")
    return p.reg.get_run(job["run_id"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="rlenv")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gate")
    g.add_argument("--domain", default="gridworld")
    g.add_argument("--reference", default="tuned")
    g.add_argument("--candidate", default="regressed")
    g.add_argument("--seed", type=int, default=7)
    g.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    p = Platform()
    ref = run_preset(p, args.domain, args.reference, args.seed)
    cand = run_preset(p, args.domain, args.candidate, args.seed)
    res = analysis.gate(ref, cand)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        for c in res["checks"]:
            print(f"{'ok  ' if c['ok'] else 'FAIL'} {c['check']}: {c['reference']} -> {c['candidate']} "
                  f"(limit {c['limit']})")
        print("GATE PASS" if res["pass"] else f"GATE BLOCKED: {', '.join(res['failing'])}")
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
