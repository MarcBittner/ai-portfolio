"""Plans the Terraform folders and keeps the part of the plan JSON the rules read.

Usage: python data/plan.py services/invoice-files [more folders]
Needs terraform on PATH (1.17.3) and the providers; no cloud account. Works in a temporary
copy, so no .terraform folder ever lands in the project.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def trim(plan):
    keep = ("address", "module_address", "mode", "type", "name", "index")
    changes = [{**{k: c[k] for k in keep if k in c},
                "change": {k: c["change"].get(k) for k in ("actions", "after", "after_unknown")}}
               for c in plan.get("resource_changes", [])]
    return {"format_version": plan["format_version"], "terraform_version": plan["terraform_version"],
            "resource_changes": changes,
            "configuration": {"root_module": plan["configuration"].get("root_module", {})}}


def run(args, cwd):
    env = {**os.environ, "CHECKPOINT_DISABLE": "1"}
    done = subprocess.run(["terraform", *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=240, check=False)
    if done.returncode:
        sys.exit(f"{cwd}: terraform {args[0]} failed\n{done.stderr}")
    return done.stdout


def plan(folder):
    folder = Path(folder)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "w"
        shutil.copytree(folder, work, ignore=shutil.ignore_patterns("plan.json", "fix*", ".terraform"))
        run(["init", "-input=false", "-no-color"], work)
        run(["plan", "-input=false", "-refresh=false", "-no-color", "-out=tfplan"], work)
        shown = json.loads(run(["show", "-json", "tfplan"], work))
        shutil.copy(work / ".terraform.lock.hcl", folder / ".terraform.lock.hcl")
    (folder / "plan.json").write_text(json.dumps(trim(shown), separators=(",", ":"), sort_keys=True) + "\n")
    print(folder, len(shown.get("resource_changes", [])), "resources", flush=True)


if __name__ == "__main__":
    for f in sys.argv[1:]:
        plan(f)
