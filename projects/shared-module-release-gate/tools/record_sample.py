"""Plans the sample release with real Terraform and the real AWS provider, and records the answers.

Usage: TF_CLI_CONFIG_FILE=<filesystem mirror config> python tools/record_sample.py /path/to/terraform

The provider gets made-up keys and a dead endpoint, and nothing is refreshed: no cloud account is used.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent.parent
sys.path[:0] = [str(HERE / "src"), str(HERE / "tests")]

from scenarios import scenarios

SCHEMA = {"aws_db_instance": 2, "aws_security_group": 1}
PROVIDER = """terraform {
  required_providers {
    aws = { source = "hashicorp/aws" }
  }
}
provider "aws" {
  region                      = "%s"
  access_key                  = "none"
  secret_key                  = "none"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
}
"""


def tfstate(states):
    resources = {}
    for name, state in states.items():
        for a, i in state.items():
            r = resources.setdefault((name, a.resource), {
                "module": f"module.{name}", "mode": "managed", "type": a.type, "name": a.name,
                "provider": 'provider["registry.terraform.io/hashicorp/aws"]', "instances": []})
            r["instances"].append({**({} if a.key is None else {"index_key": a.key}),
                                   "schema_version": SCHEMA.get(a.type, 0), "attributes": i.attributes,
                                   "sensitive_attributes": [[{"type": "get_attr", "value": v}]
                                                            for v in sorted(i.secret)]})
    return {"version": 4, "terraform_version": "1.17.3", "serial": 1, "lineage": "x", "outputs": {},
            "resources": list(resources.values())}


def local_call(name, call):
    """The workspace file, reading the module from ./m and named after the workspace, so several fit in one root."""
    call = re.sub(r"  version .*\n", "", re.sub(r"source .*\n", 'source = "./m"\n', call))
    call = call.replace('module "db"', f'module "{name}"').replace("module.db.", f"module.{name}.")
    return call.replace('output "', f'output "{name}_')


def record(tf, scenario, region, jobs):
    env = {**os.environ, "CHECKPOINT_DISABLE": "1", "AWS_ENDPOINT_URL": "http://127.0.0.1:9", "AWS_MAX_ATTEMPTS": "1"}
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)

        def run(*args):
            r = subprocess.run([tf, *args], check=False, cwd=root, env=env, capture_output=True, text=True)
            if r.returncode:
                sys.exit(f"{scenario} {region}: {r.stderr}")
            return r.stdout

        (root / "m").mkdir()
        for file, text in jobs[0][2].items():
            (root / "m" / file).write_text(text)
        calls = "\n".join(local_call(name, call) for _, name, _, _, call, _ in jobs)
        (root / "main.tf").write_text(PROVIDER % region + calls)
        (root / "terraform.tfstate").write_text(json.dumps(tfstate({j[1]: j[5] for j in jobs})))
        run("init")
        run("plan", "-refresh=false", "-out=p")
        out = {}
        for c in json.loads(run("show", "-json", "p"))["resource_changes"]:
            name = c["module_address"].split(".")[1]
            e = {"actions": c["change"]["actions"]}
            if "previous_address" in c:
                e["was"] = c["previous_address"].replace(f"module.{name}.", "module.db.")
            if forced := sorted({p[0] for p in c["change"].get("replace_paths", [])}):
                e["forced_by"] = forced
            out.setdefault(name, {})[c["address"].replace(f"module.{name}.", "module.db.")] = e
    return scenario, out


if __name__ == "__main__":
    tf = os.path.abspath(sys.argv[1])
    groups = {}
    for job in scenarios():
        groups.setdefault((job[0], next(iter(job[5].values())).attributes["region"]), []).append(job)
    plans = {}
    with ThreadPoolExecutor(4) as pool:
        for scenario, out in pool.map(lambda g: record(tf, *g[0], g[1]), groups.items()):
            plans.setdefault(scenario, {}).update(out)
    version = json.loads(subprocess.run([tf, "version", "-json"], check=False, capture_output=True, text=True).stdout)
    (HERE / "tests/golden/sample.json").write_text(
        json.dumps({"terraform": version["terraform_version"], "plans": plans}, indent=1) + "\n")
