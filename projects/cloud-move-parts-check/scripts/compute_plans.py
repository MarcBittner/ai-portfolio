"""Run `tofu plan` for every choice on both clouds and keep what it printed.

    python scripts/compute_plans.py infra plans.json

No cloud account is used: the AWS provider is told to skip its checks, and both
providers get the word "mock" where they want a credential.
"""

import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

CHOICES = {
    "queue": ("managed", "nats", "eventbridge"),
    "database": ("managed", "cnpg"),
    "signin": ("keycloak", "cognito"),
    "grant": ("exact", "wildcard"),
}
CLOUDS = ("aws", "gcp")
TOFU = os.environ.get("TOFU", "tofu")


def key(choice: dict) -> str:
    return "-".join(choice[name] for name in CHOICES)


def run(args: list, cwd: Path, env: dict) -> subprocess.CompletedProcess:
    return subprocess.run([TOFU, *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=600)


def blocks(text: str) -> dict:
    """The plan as printed, cut into one piece per resource."""
    found = {}
    for match in re.finditer(r"^  # (\S+) will be \w+.*?^    }\n", text, re.M | re.S):
        found[match.group(1)] = match.group(0).rstrip()
    return found


def plan(cloud_dir: Path, env: dict, choice: dict, scratch: Path) -> dict:
    out = scratch / f"{cloud_dir.name}-{key(choice)}.tfplan"
    args = ["plan", "-input=false", "-no-color", "-refresh=false", "-lock=false", f"-out={out}"]
    args += [f"-var={name}={value}" for name, value in choice.items()]
    done = run(args, cloud_dir, env)
    if done.returncode != 0:
        error = done.stderr[done.stderr.find("Error:"):].strip()
        if "Invalid value for variable" not in error:
            raise SystemExit(f"tofu plan failed for {cloud_dir.name} {key(choice)}:\n{done.stderr}")
        return {"ok": False, "error": error, "resources": []}
    data = json.loads(run(["show", "-json", str(out)], cloud_dir, env).stdout)
    text = blocks(run(["show", "-no-color", str(out)], cloud_dir, env).stdout)
    resources = [
        {
            "address": change["address"],
            "type": change["type"],
            "name": change["name"],
            "values": change["change"]["after"],
            "text": text[change["address"]],
        }
        for change in data["resource_changes"]
        if change["mode"] == "managed"
    ]
    return {"ok": True, "error": "", "resources": resources}


def main(infra: Path, target: Path) -> None:
    result = {"plans": {}, "versions": {}}
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        for cloud in CLOUDS:
            work = scratch / cloud
            shutil.copytree(infra / cloud, work, ignore=shutil.ignore_patterns(".terraform"))
            env = {
                **os.environ,
                "AWS_ACCESS_KEY_ID": "mock",
                "AWS_SECRET_ACCESS_KEY": "mock",
                "GOOGLE_OAUTH_ACCESS_TOKEN": "mock",
                "CHECKPOINT_DISABLE": "1",
            }
            init = run(["init", "-input=false", "-no-color", "-lockfile=readonly"], work, env)
            if init.returncode != 0:
                raise SystemExit(init.stderr)
            version = json.loads(run(["version", "-json"], work, env).stdout)
            result["versions"]["OpenTofu"] = version["terraform_version"]
            for source, number in version["provider_selections"].items():
                result["versions"][source.split("/")[-1] + " provider"] = number
            combos = [dict(zip(CHOICES, values, strict=True)) for values in itertools.product(*CHOICES.values())]
            one = partial(plan, work, env, scratch=scratch)
            with ThreadPoolExecutor(max_workers=2) as pool:
                plans = pool.map(lambda c, one=one: one(choice=c), combos)
                result["plans"][cloud] = {key(c): p for c, p in zip(combos, plans, strict=True)}
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
