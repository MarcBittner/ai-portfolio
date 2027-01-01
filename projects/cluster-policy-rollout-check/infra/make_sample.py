"""Write the unit folders, the state before the change, and the plans that Terragrunt makes from them.

It then makes the edits of the release plan in a copy and plans three units again, for tests/replanned.

Needs terraform and terragrunt on PATH, and the databricks provider 1.90.0 in a mirror folder:
  python infra/make_sample.py WORKDIR MIRROR
No workspace is contacted: the plans are made from the state file with -refresh=false.
"""

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLE = HERE.parent / "src" / "policy_rollout" / "sample"
REPLANNED = HERE.parent / "tests" / "replanned"

OLD = {
    "cluster_type": {"type": "fixed", "value": "job"},
    "spark_version": {"type": "regex", "pattern": r"1[3-6]\.[0-9]+\.x-scala2\.1[23]"},
    "node_type_id": {
        "type": "allowlist",
        "values": ["i3.xlarge", "i3.2xlarge", "m5d.xlarge", "m5d.2xlarge", "r5d.2xlarge"],
    },
    "autoscale.max_workers": {"type": "range", "maxValue": 40, "isOptional": True},
}

# unit: policy id, key and groups before the change, key and groups after it
UNITS = {
    "data-nonprod/sandbox-dev": ("D0A1000000000011", "jobs", ["job-runners"], "jobs", ["job-runners"]),
    "data-nonprod/river-gauges-test": ("D0A1000000000012", "jobs", ["job-runners"], "jobs", ["job-runners"]),
    "data-prod/river-gauges-prod": ("E1B2000000000021", "jobs", ["job-runners"], "jobs", ["job-runners"]),
    "data-prod/soil-survey-prod": ("E1B2000000000022", "jobs", ["job-runners"], "jobs", ["job-runners"]),
    "data-prod/air-quality-prod": ("E1B2000000000023", "jobs", ["job-runners"], "scheduled-jobs", ["job-runners"]),
    "data-prod/land-cover-prod": ("E1B2000000000024", "jobs", ["job-runners"], "jobs", ["job-runners"]),
    "shared-services/finance-prod": (
        "F2C3000000000031",
        "jobs",
        ["finance-engineers", "job-runners"],
        "jobs",
        ["job-runners"],
    ),
}
OVERRIDES = {
    "data-prod/land-cover-prod": {"autoscale.max_workers": {"type": "range", "maxValue": 32, "isOptional": True}}
}

UNIT = """include "root" {
  path = find_in_parent_folders("root.hcl")
}

locals {
  shared   = jsondecode(file("${get_terragrunt_dir()}/../../../_shared/jobs-policy.json"))
  own_file = "${get_terragrunt_dir()}/jobs-policy.override.json"
  own      = jsondecode(fileexists(local.own_file) ? file(local.own_file) : "{}")
}

inputs = {
  policies = {
    KEY = {
      name       = "Scheduled jobs"
      definition = jsonencode(merge(local.shared, local.own))
      can_use    = GROUPS
    }
  }
}
"""


def state(policy_id: str, key: str, groups: list[str]) -> dict:
    provider = 'provider["registry.terraform.io/databricks/databricks"]'
    policy = {
        "id": policy_id,
        "policy_id": policy_id,
        "name": "Scheduled jobs",
        "definition": json.dumps(OLD, separators=(",", ":"), sort_keys=True),
        "description": None,
        "libraries": [],
        "max_clusters_per_user": None,
        "policy_family_definition_overrides": None,
        "policy_family_id": None,
    }
    access = {
        "id": f"/cluster-policies/{policy_id}",
        "cluster_policy_id": policy_id,
        "object_type": "cluster-policy",
        "access_control": [
            {"group_name": g, "permission_level": "CAN_USE", "service_principal_name": "", "user_name": ""}
            for g in groups
        ],
    }

    def resource(kind: str, name: str, attributes: dict) -> dict:
        instance = {"index_key": key, "schema_version": 0, "attributes": attributes, "sensitive_attributes": []}
        return {"mode": "managed", "type": kind, "name": name, "provider": provider, "instances": [instance]}

    return {
        "version": 4,
        "terraform_version": "1.9.8",
        "serial": 7,
        "lineage": f"sample-{policy_id.lower()}",
        "outputs": {},
        "resources": [
            resource("databricks_cluster_policy", "this", policy),
            resource("databricks_permissions", "use", access),
        ],
        "check_results": None,
    }


def main(work: Path, mirror: Path) -> None:
    for unit, (policy_id, old_key, old_groups, key, groups) in UNITS.items():
        folder = HERE / "live" / unit / "cluster-policies"
        folder.mkdir(parents=True, exist_ok=True)
        text = UNIT.replace("KEY", key if "-" not in key else f'"{key}"').replace("GROUPS", json.dumps(groups))
        (folder / "terragrunt.hcl").write_text(text)
        if unit in OVERRIDES:
            (folder / "jobs-policy.override.json").write_text(json.dumps(OVERRIDES[unit], indent=2) + "\n")
        target = work / "state" / unit / "cluster-policies"
        target.mkdir(parents=True, exist_ok=True)
        (target / "terraform.tfstate").write_text(json.dumps(state(policy_id, old_key, old_groups)))
    rc = work / "terraformrc"
    rc.write_text(f'provider_installation {{\n  filesystem_mirror {{\n    path = "{mirror}"\n  }}\n}}\n')
    env = os.environ | {
        "TF_CLI_CONFIG_FILE": str(rc),
        "STATE_DIR": str(work / "state"),
        "TG_DOWNLOAD_DIR": str(work / "cache"),
        "CHECKPOINT_DISABLE": "1",
        "DATABRICKS_TOKEN": "not-a-real-token",
    }
    plan_all(HERE, work / "plans", env, list(UNITS), SAMPLE / "plans")
    replan(work, env)


def plan_all(infra: Path, out: Path, env: dict, units: list[str], keep: Path) -> None:
    shutil.rmtree(out, ignore_errors=True)
    command = ["terragrunt", "run", "--all", "--non-interactive", "--json-out-dir", str(out), "--queue-strict-include"]
    for unit in units:
        command += ["--queue-include-dir", f"{unit}/cluster-policies"]
    subprocess.run([*command, "--", "plan", "-refresh=false"], cwd=infra / "live", env=env, check=True)
    for unit in units:
        plan = json.loads((out / unit / "cluster-policies" / "tfplan.json").read_text())
        target = keep / unit / "cluster-policies"
        target.mkdir(parents=True, exist_ok=True)
        (target / "tfplan.json").write_text(json.dumps(plan, indent=1) + "\n")


def replan(work: Path, env: dict) -> None:
    """Use the files exactly as the tool writes them."""
    sys.path.insert(0, str(HERE.parent / "src"))
    from policy_rollout import sample
    from policy_rollout.release import moved_blocks, override_file
    from policy_rollout.rollout import check

    river, air, finance = "data-prod/river-gauges-prod", "data-prod/air-quality-prod", "shared-services/finance-prod"
    at = datetime.fromisoformat(sample.inventory()["apply_at"])
    units = {u["unit"]: u for u in check(sample.workspaces(), {}, at, sample.inventory()["node_types"])["units"]}
    copy = work / "infra"
    shutil.rmtree(copy, ignore_errors=True)
    shutil.copytree(HERE, copy, ignore=shutil.ignore_patterns(".terragrunt-cache", "__pycache__"))
    rules = next(iter(units[f"{river}/cluster-policies"]["override"].values()))
    (copy / "live" / river / "cluster-policies" / "jobs-policy.override.json").write_text(override_file(rules))
    hcl = copy / "live" / air / "cluster-policies" / "terragrunt.hcl"
    hcl.write_text(hcl.read_text() + "\n" + moved_blocks(units[f"{air}/cluster-policies"]["rename"]) + "\n")
    hcl = copy / "live" / finance / "cluster-policies" / "terragrunt.hcl"
    hcl.write_text(hcl.read_text().replace('["job-runners"]', '["finance-engineers", "job-runners"]'))
    plan_all(copy, work / "replanned", env, [river, air, finance], REPLANNED)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
