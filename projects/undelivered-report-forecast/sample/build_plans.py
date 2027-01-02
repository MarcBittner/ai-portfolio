"""Plan every step of each choice with the real Terraform and AWS provider, without an account.

For each choice a test file is written to sample/terraform/tests: apply everything on "old", then for
each step plan it and apply it, against mock_provider "aws". The plan records of `terraform test
-json -verbose` are kept in the package. Needs terraform on PATH:

    terraform -chdir=sample/terraform init
    python3 sample/build_plans.py
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from reportforecast import engine  # noqa: E402

TF = ROOT / "sample/terraform"


def test_file(estate, steps):
    words = {p: "old" for p in estate.partners}

    def block(name, command):
        rows = "\n".join(f'      {p} = "{w}"' for p, w in words.items())
        head = f'run "{name}" {{\n  command = {command}\n  variables {{\n    profile_by_partner = {{'
        return f"{head}\n{rows}\n    }}\n  }}\n}}\n"

    text = ["# Written by sample/build_plans.py.", 'mock_provider "aws" {}', "", block("start", "apply")]
    for number, step in enumerate(steps):
        words.update({p: "new" for p in step["partners"]})
        text += [block(f"step_{number}", "plan"), block(f"apply_{number}", "apply")]
    return "\n".join(text)


def without_nulls(value):
    if isinstance(value, dict):
        return {k: without_nulls(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [without_nulls(v) for v in value]
    return value


def main():
    estate = engine.load()
    (TF / "tests").mkdir(exist_ok=True)
    plans, versions = {}, {}
    for choice in ("tonight", "thursday", "partner"):
        file = TF / "tests" / f"{choice}.tftest.hcl"
        file.write_text(test_file(estate, engine.steps(estate, choice)))
        subprocess.run(["terraform", "fmt", str(file)], check=True, capture_output=True, timeout=300)
        done = subprocess.run(
            ["terraform", f"-chdir={TF}", "test", f"-filter=tests/{choice}.tftest.hcl", "-json", "-verbose"],
            capture_output=True, text=True, timeout=300,
        )
        lines = [json.loads(line) for line in done.stdout.splitlines()]
        if done.returncode:
            sys.exit("\n".join(line.get("@message", "") for line in lines) + done.stderr)
        found = {line["@testrun"]: line["test_plan"] for line in lines if "test_plan" in line}
        plans[choice] = [
            {"resource_changes": [
                {"address": r["address"], "type": r["type"],
                 "change": {k: without_nulls(r["change"].get(k)) for k in ("actions", "before", "after")}}
                for r in found[f"step_{n}"]["resource_changes"]
            ]}
            for n in range(len(engine.steps(estate, choice)))
        ]
    shown = subprocess.run(["terraform", f"-chdir={TF}", "version", "-json"], capture_output=True, text=True, timeout=300)
    info = json.loads(shown.stdout)
    versions = {"terraform": info["terraform_version"],
                "provider_aws": info["provider_selections"]["registry.terraform.io/hashicorp/aws"]}
    target = ROOT / "src/reportforecast/data/plans.json"
    target.write_text(json.dumps({**versions, "stand_in": 'mock_provider "aws"', "plans": plans}, indent=0) + "\n")
    print(versions, {c: len(p) for c, p in plans.items()})


if __name__ == "__main__":
    main()
