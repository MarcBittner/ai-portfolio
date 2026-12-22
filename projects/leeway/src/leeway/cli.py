import argparse
import json
import sys
from pathlib import Path

from . import adapter, build, gate, leak, report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="leeway", description="How much may an AI decide alone, from past expert decisions.")
    ap.add_argument("command", choices=["ingest", "learn", "build", "gate", "report", "serve", "mcp"])
    ap.add_argument("-c", "--adapter", action="append", type=Path, help="adapter yaml; repeat for several")
    ap.add_argument("--raw", type=Path, default=build.ROOT / "raw")
    ap.add_argument("--out", type=Path, default=build.ROOT / "artifacts")
    ap.add_argument("--baseline", type=Path, help="rules.lock from an accepted run")
    ap.add_argument("--no-pairs", action="store_true")
    args = ap.parse_args(argv)
    adapters = args.adapter or sorted((build.ROOT / "adapters").glob("*.yaml"))

    if args.command == "serve":
        import uvicorn

        from .server import create_app

        uvicorn.run(create_app(args.out), host="0.0.0.0", port=8080, proxy_headers=True, access_log=False)
        return 0
    if args.command == "mcp":
        from . import store
        from .mcp_server import create

        create(store.load(args.out)).run("stdio")
        return 0

    failed = False
    for path in adapters:
        cfg, crit_dir = build.paths(path)
        out = args.out / cfg["slug"]
        if args.command == "ingest":
            print(cfg["slug"], adapter.ingest(path, args.raw, out))
        elif args.command == "learn":
            print(cfg["slug"], len(build.learn_step(out, cfg, crit_dir)), "case types")
        elif args.command == "build":
            embed = None
            if not args.no_pairs:
                from .pairs import SmallEmbedding

                embed = SmallEmbedding(cache_dir=str(build.ROOT / "models"))
            m = build.build(path, args.raw, args.out, embed)
            print(cfg["slug"], m["counts"], m["build_seconds"])
            if cfg["slug"] == "dmhc":
                leak.write(out / "train.jsonl", args.out / "leak_probe.json")
        elif args.command == "report":
            report.write(out, json.loads((out / "map.json").read_text()))
            print("wrote", out / "report.html")
        else:
            mapping = build.map_step(out, cfg, crit_dir)
            now = {t["type"]: t for t in mapping["types"]}
            baseline = json.loads((args.baseline or out / "rules.lock").read_text())
            for name, was in baseline.items():
                t = now.get(name)
                if not t or t["verdict"] != was["verdict"] or t["floor"] < mapping["target"]:
                    failed = True
                    got = f"{t['verdict']}, floor {t['floor']:.3f}" if t else "gone"
                    print(f"FAIL {cfg['slug']} {name}: was {was['verdict']}, now {got} (target {mapping['target']:.2f})")
            earned = sum(was["verdict"] == "run_alone" for was in baseline.values())
            print(cfg["slug"], f"checked at target {mapping['target']:.2f}: {earned} kinds where an AI rule earned it, "
                  f"{len(baseline) - earned} approved without review (no AI needed); z = {gate.Z}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
