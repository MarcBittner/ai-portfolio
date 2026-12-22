#!/usr/bin/env python3
"""Make the plan and state JSON in this folder with a real terraform, offline.

No AWS account and no network API: the provider is given dummy keys, told to skip
every account lookup, and pointed at a closed local port. See README.md.
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
TF_SRC = HERE.parent / "terraform"
TERRAFORM = os.environ.get("TERRAFORM", "terraform")
OUT = pathlib.Path(os.environ.get("PLANS_OUT", HERE))

OVERRIDE = """provider "aws" {
  access_key                  = "offline"
  secret_key                  = "offline"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
  endpoints {
    elasticache = "http://127.0.0.1:9"
    ec2         = "http://127.0.0.1:9"
    cloudwatch  = "http://127.0.0.1:9"
    sts         = "http://127.0.0.1:9"
  }
}
"""

# The lab the tool reviews has 3 primaries with 1 replica each.
CASES = {
    "safe-add-replica": {"vars": {"replicas_per_shard": 2}},
    "replace-kms-key": {
        "vars": {"kms_key_id": "arn:aws:kms:us-east-1:EXAMPLE:key/example-customer-key"}
    },
    "risky-settings": {
        "vars": {
            "automatic_failover_enabled": False,
            "multi_az_enabled": False,
            "reserved_memory_percent": 5,
            "maxmemory_policy": "allkeys-lru",
        }
    },
    "scale-out-add-shard": {"vars": {"shards": 4}},
    "drift": {"base": {"shards": 4, "replicas_per_shard": 2}, "vars": {}, "state": True},
}


def run(work, *args):
    env = dict(os.environ, AWS_EC2_METADATA_DISABLED="true", TF_IN_AUTOMATION="1")
    for name in list(env):
        if name.startswith("AWS_") and name != "AWS_EC2_METADATA_DISABLED":
            del env[name]
    done = subprocess.run(
        [TERRAFORM, f"-chdir={work}", *args], env=env, capture_output=True, text=True
    )
    if done.returncode:
        sys.exit(f"terraform {' '.join(args)} failed:\n{done.stdout}{done.stderr}")
    return done.stdout


def plan(work, state, variables):
    (work / "terraform.tfstate").unlink(missing_ok=True)
    if state:
        (work / "terraform.tfstate").write_text(json.dumps(state))
    flags = [f"-var={k}={json.dumps(v) if not isinstance(v, str) else v}" for k, v in variables.items()]
    run(work, "plan", "-refresh=false", "-input=false", "-no-color", "-out=tfplan",
        "-var-file=example.tfvars", *flags)
    return json.loads(run(work, "show", "-json", "tfplan"))


def modules(module):
    yield module
    for child in module.get("child_modules", []):
        yield from modules(child)


def made_up_id(resource):
    values = resource["values"]
    for key in ("replication_group_id", "user_group_id", "user_id", "alarm_name", "name"):
        if values.get(key):
            return values[key]
    if resource["type"] == "aws_security_group":
        return "sg-example0000000001"
    return "sgr-example" + str(resource.get("index", 0))


def sensitive_paths(marks, path=()):
    """Terraform keeps in state which attributes are sensitive; without it a plan shows updates."""
    if marks is True:
        return [list(path)]
    if isinstance(marks, dict):
        steps = [({"type": "get_attr", "value": k}, v) for k, v in marks.items()]
    elif isinstance(marks, list):
        steps = [({"type": "index", "value": {"type": "number", "value": i}}, v) for i, v in enumerate(marks)]
    else:
        return []
    return [p for step, v in steps for p in sensitive_paths(v, (*path, step))]


def prior_state(baseline, version):
    """A state file as if the baseline had been applied. Ids are made up and say so."""
    grouped = {}
    planned = [r for m in modules(baseline["planned_values"]["root_module"]) for r in m.get("resources", [])]
    group = next(r for r in planned if r["type"] == "aws_security_group")
    group_id = made_up_id(group)
    for resource in planned:
        address = resource["address"]
        attributes = dict(resource["values"])
        attributes["id"] = made_up_id(resource)
        attributes["arn"] = f"arn:aws:example:us-east-1:EXAMPLE:{attributes['id']}"
        kind = resource["type"]
        if kind == "aws_elasticache_replication_group":
            attributes.update(
                security_group_ids=[group_id],
                configuration_endpoint_address=f"{attributes['id']}.example.invalid",
                cluster_enabled=True,
                cluster_mode="enabled",
                engine_version_actual=attributes["engine_version"] + ".0",
                member_clusters=[],
                security_group_names=[],
            )
        if kind == "aws_security_group":
            attributes.update(egress=[], ingress=[])
        if kind == "aws_vpc_security_group_ingress_rule":
            attributes.update(security_group_id=group_id, security_group_rule_id=attributes["id"])
        module = address[: address.index("." + kind + ".")] if not address.startswith(kind) else None
        key = (module, kind, resource["name"])
        entry = grouped.setdefault(
            key,
            {"mode": "managed", "type": kind, "name": resource["name"],
             "provider": 'provider["registry.terraform.io/hashicorp/aws"]', "instances": []},
        )
        if module:
            entry["module"] = module
        instance = {"schema_version": resource["schema_version"], "attributes": attributes}
        instance["sensitive_attributes"] = sensitive_paths(resource.get("sensitive_values", {}))
        if "index" in resource:
            instance["index_key"] = resource["index"]
        if kind == "aws_elasticache_parameter_group":
            instance["create_before_destroy"] = True
        entry["instances"].append(instance)
    return {"version": 4, "terraform_version": version, "serial": 1,
            "lineage": "00000000-0000-0000-0000-000000000000", "outputs": {},
            "resources": list(grouped.values())}


def changed(document):
    return {
        r["address"]: r["change"]["actions"]
        for r in document.get("resource_changes", [])
        if r["change"]["actions"] not in (["no-op"], ["read"])
    }


def main():
    scratch = pathlib.Path(tempfile.mkdtemp(prefix="cr-plans-"))
    try:
        shutil.copytree(TF_SRC, scratch / "tf", ignore=shutil.ignore_patterns(".terraform*"))
        work = scratch / "tf" / "examples" / "device-lookup"
        (work / "override.tf").write_text(OVERRIDE)
        run(work, "init", "-input=false", "-no-color")
        version = json.loads(run(work, "version", "-json"))["terraform_version"]
        for name, case in CASES.items():
            base = case.get("base", {})
            state = prior_state(plan(work, None, base), version)
            control = changed(plan(work, state, base))
            if control:
                sys.exit(f"{name}: the control plan must be empty, got {json.dumps(control, indent=2)}")
            document = plan(work, state, {**base, **case["vars"]})
            out = OUT / name
            out.mkdir(parents=True, exist_ok=True)
            write(out / "plan.json", document)
            if case.get("state"):
                (work / "terraform.tfstate").write_text(json.dumps(state))
                write(out / "state.json", json.loads(run(work, "show", "-json", "terraform.tfstate")))
            summary = changed(document)
            print(f"{name}: control empty; {len(summary)} resources change")
            for address, actions in summary.items():
                if "cloudwatch" not in address:
                    print(f"    {'+'.join(actions):14} {address}")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def write(path, document):
    text = json.dumps(document, indent=1, sort_keys=True) + "\n"
    leaked = re.findall(r"(?<![\w.])\d{12}(?![\w.])|AKIA[0-9A-Z]{16}|ASIA[0-9A-Z]{16}", text)
    if leaked:
        sys.exit(f"{path}: looks like an account id or key: {leaked[:3]}")
    path.write_text(text)


if __name__ == "__main__":
    main()
