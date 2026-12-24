#!/usr/bin/env python3
"""Make every plan.json in this folder with a real terraform, offline.

No cloud account is used. The provider gets dummy keys, skips its account lookups and is pointed
at a closed local port. The prior state is built here from a first plan, with made-up ids, as if
the baseline had been applied; a control plan against it must show no changes.

  TERRAFORM=/path/to/terraform ./make-plans.py
"""
import concurrent.futures
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
TERRAFORM = os.environ.get("TERRAFORM", "terraform")
ACCOUNT = "111122223333"
OVERRIDE = """provider "aws" {
  region                      = "eu-central-1"
  access_key                  = "offline"
  secret_key                  = "offline"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
  endpoints {
    iam = "http://127.0.0.1:9"
    kms = "http://127.0.0.1:9"
    ssm = "http://127.0.0.1:9"
    sts = "http://127.0.0.1:9"
  }
}
"""


def run(work, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("AWS_")}
    env.update(AWS_EC2_METADATA_DISABLED="true", TF_IN_AUTOMATION="1", CHECKPOINT_DISABLE="1")
    done = subprocess.run([TERRAFORM, f"-chdir={work}", *args], env=env, capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"terraform {' '.join(args)} failed:\n{done.stdout}{done.stderr}")
    return done.stdout


def plan(work, state):
    (work / "terraform.tfstate").unlink(missing_ok=True)
    if state:
        (work / "terraform.tfstate").write_text(json.dumps(state))
    run(work, "plan", "-refresh=false", "-input=false", "-no-color", "-out=tfplan")
    return json.loads(run(work, "show", "-json", "tfplan"))


def modules(module):
    yield module
    for child in module.get("child_modules", []):
        yield from modules(child)


def finish(resource):
    """The values AWS would have added, made up."""
    kind, v = resource["type"], dict(resource["values"])
    if "tags" in v:
        v["tags_all"] = {}
    if kind == "aws_kms_key":
        v["key_id"] = v["id"] = f"example-{resource['index']}"
        v["arn"] = f"arn:aws:kms:eu-central-1:{ACCOUNT}:key/{v['id']}"
    elif kind == "aws_kms_alias":
        v["id"] = v["name"]
        v["arn"] = f"arn:aws:kms:eu-central-1:{ACCOUNT}:{v['name']}"
    elif kind == "aws_iam_role":
        v.update(id=v["name"], arn=f"arn:aws:iam::{ACCOUNT}:role/{v['name']}", unique_id=f"EXAMPLE{v['name']}",
                 create_date="2026-01-01T00:00:00Z", inline_policy=[], managed_policy_arns=[], name_prefix="")
    elif kind == "aws_iam_role_policy":
        v.update(id=f"{v['role']}:{v['name']}", name_prefix="")
    elif kind == "aws_iam_openid_connect_provider":
        v["arn"] = v["id"] = f"arn:aws:iam::{ACCOUNT}:oidc-provider/token.actions.githubusercontent.com"
        v["thumbprint_list"] = []
    elif kind == "aws_ssm_parameter":
        v.update(id=v["name"], arn=f"arn:aws:ssm:eu-central-1:{ACCOUNT}:parameter{v['name']}", version=1,
                 data_type="text", insecure_value=None, key_id="", allowed_pattern="", description="", tier="Standard")
    return v


def prior_state(work, version):
    """Plan, fill in the made-up ids, and resolve what depended on them."""
    document = plan(work, None)
    grouped, key_of = {}, {}
    planned = [r for m in modules(document["planned_values"]["root_module"]) for r in m.get("resources", [])]
    planned.sort(key=lambda r: r["type"] != "aws_kms_key")
    slots = document["variables"]["slots"]["value"] if "slots" in document["variables"] else {}
    for r in planned:
        v = finish(r)
        if r["type"] == "aws_kms_key":
            key_of[r["index"]] = v
        if r["type"] == "aws_kms_alias":
            target = key_of[slots[r["index"]]]
            v.update(target_key_id=target["key_id"], target_key_arn=target["arn"])
        if r["type"] == "aws_iam_role_policy" and "index" in r:
            v["policy"] = json.dumps({"Statement": [{"Action": ["kms:Sign", "kms:GetPublicKey"], "Effect": "Allow",
                                      "Resource": key_of[r["index"]]["arn"]}], "Version": "2012-10-17"}, separators=(",", ":"))
        address = r["address"]
        module = address[: address.index("." + r["type"] + ".")] if address.startswith("module.") else None
        entry = grouped.setdefault((module, r["type"], r["name"]), {
            "mode": "managed", "type": r["type"], "name": r["name"],
            "provider": 'provider["registry.terraform.io/hashicorp/aws"]', "instances": []})
        if module:
            entry["module"] = module
        instance = {"schema_version": r["schema_version"], "attributes": v}
        if r["type"] == "aws_ssm_parameter":
            instance["sensitive_attributes"] = [[{"type": "get_attr", "value": n}] for n in ("value", "value_wo")]
        if "index" in r:
            instance["index_key"] = r["index"]
        entry["instances"].append(instance)
    return {"version": 4, "terraform_version": version, "serial": 1,
            "lineage": "00000000-0000-0000-0000-000000000000", "outputs": {}, "resources": list(grouped.values())}


def changed(document):
    return {r["address"]: "+".join(r["change"]["actions"]) for r in document["resource_changes"]
            if r["change"]["actions"] not in (["no-op"], ["read"])}


def must_be_empty(document):
    if changed(document):
        for r in document["resource_changes"]:
            before, after = r["change"]["before"] or {}, r["change"]["after"] or {}
            print(r["address"], r["change"].get("after_unknown"), {k: (before.get(k), after.get(k)) for k in {*before, *after} if before.get(k) != after.get(k)})
        sys.exit("the control plan must be empty")


def patched(scratch, name, *diffs):
    work = scratch / name
    shutil.copytree(HERE / "terraform", work, ignore=shutil.ignore_patterns(".terraform*"))
    for diff in diffs:
        subprocess.run(["patch", "-s", "-p1", "-i", str(HERE / "changes" / diff / "change.diff")], cwd=work, check=True)
    (work / "override.tf").write_text(OVERRIDE)
    run(work, "init", "-input=false", "-no-color")
    return work


def write(folder, document):
    document.pop("timestamp", None)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "plan.json").write_text(json.dumps(document, indent=1, sort_keys=True) + "\n")


def main():
    scratch = pathlib.Path(tempfile.mkdtemp(prefix="loss-map-plans-"))
    try:
        work = patched(scratch, "deployed")
        version = json.loads(run(work, "version", "-json"))["terraform_version"]
        deployed = prior_state(work, version)
        control = plan(work, deployed)
        must_be_empty(control)
        write(HERE / "terraform", control)

        work = patched(scratch, "fixed", "fix-second-signature")
        fix = plan(work, deployed)
        write(HERE / "changes" / "fix-second-signature", fix)
        print("fix-second-signature", changed(fix))
        fixed = prior_state(work, version)
        must_be_empty(plan(work, fixed))

        names = sorted(f.name for f in (HERE / "changes").iterdir() if f.is_dir() and f.name != "fix-second-signature")
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            plans = pool.map(lambda n: plan(patched(scratch, n, "fix-second-signature", n), fixed), names)
            for name, document in zip(names, plans):
                write(HERE / "changes" / name, document)
                print(name, changed(document))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    main()
