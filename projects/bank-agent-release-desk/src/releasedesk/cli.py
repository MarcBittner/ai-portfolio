"""`python -m releasedesk.cli agent.json --out k8s/` runs the same release checks in a pipeline."""

import argparse
import asyncio
import json
import pathlib
import sys

from .release import AuditLog, release
from .spec import AGENTS, MODELS, AgentSpec
from .tools import build_server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run release checks on an agent spec")
    parser.add_argument("spec", type=pathlib.Path)
    parser.add_argument("--out", type=pathlib.Path, help="write the deployment files here when released")
    args = parser.parse_args(argv)
    spec = AgentSpec.model_validate_json(args.spec.read_text())
    if spec.agent not in AGENTS or spec.model not in MODELS:
        print(json.dumps({"error": "unknown agent or model", "agents": list(AGENTS), "models": list(MODELS)}))
        return 2
    report = asyncio.run(release(spec, build_server(), AuditLog()))
    for check in report["checks"]:
        print(f"{'PASS' if check['ok'] else 'FAIL'}  {check['name']}: {check['detail']}")
    print(report["decision"].upper())
    if args.out and report["files"]:
        args.out.mkdir(parents=True, exist_ok=True)
        for name, text in report["files"].items():
            (args.out / name).write_text(text)
    return 0 if report["decision"] == "released" else 1


if __name__ == "__main__":
    sys.exit(main())
