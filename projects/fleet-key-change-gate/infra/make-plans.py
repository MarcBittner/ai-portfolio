#!/usr/bin/env python3
"""Make the sample plans with the real Terraform and providers, offline, without an account.

usage: TERRAFORM=/path/terraform MIRROR=/path/provider-mirror python3 infra/make-plans.py

The starting state is not written by hand: Terraform plans the configuration on an empty state,
and this script fills in only what the plan calls unknown (ids, invented secrets). A second plan
then has to report no changes before any sample is made.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TF = os.environ["TERRAFORM"]
MIRROR = os.environ["MIRROR"]
WORK = Path(tempfile.mkdtemp(prefix="plans-"))
ARN = "arn:aws-us-gov"

rc = WORK / "terraformrc"
rc.write_text(f'provider_installation {{\n  filesystem_mirror {{ path = "{MIRROR}" }}\n}}\ndisable_checkpoint = true\n')
ENV = {**os.environ, "TF_CLI_CONFIG_FILE": str(rc), "TF_IN_AUTOMATION": "1"}


def tf(cwd, *args):
    p = subprocess.run([TF, *args], cwd=cwd, env=ENV, capture_output=True, text=True, check=False)
    if p.returncode:
        sys.exit(f"terraform {' '.join(args)}\n{p.stdout}\n{p.stderr}")
    return p.stdout


def plan(cwd, *args):
    tf(cwd, "plan", "-refresh=false", "-input=false", "-lock=false", "-out=p.bin", *args)
    return json.loads(tf(cwd, "show", "-json", "p.bin"))


def key_id(rc_):
    old = rc_["name"] == "sensor"
    return "DEMO" + rc_["index"].upper().replace("-", "") + ("A" if old else "B")


def unknowns(rc_, state):
    """Values for what only the cloud could know."""
    t, after = rc_["type"], rc_["change"]["after"]
    if t == "aws_iam_user":
        n = after["name"]
        return {"id": n, "arn": f"{ARN}:iam::000000000000:user/{n}", "unique_id": "DEMOUSER" + n.upper().replace("-", ""),
                "tags_all": after.get("tags") or {}}
    if t == "aws_iam_access_key":
        return {"id": key_id(rc_), "create_date": "2026-01-15T09:00:00Z", "secret": "invented-secret-" + key_id(rc_).lower(),
                "ses_smtp_password_v4": "invented-smtp-" + key_id(rc_).lower(), "user": user_of(rc_)}
    if t == "aws_secretsmanager_secret":
        arn = f"{ARN}:secretsmanager:us-gov-west-1:000000000000:secret:{after['name']}-demo01"
        return {"id": arn, "arn": arn, "name_prefix": "", "policy": "", "tags_all": {}}
    if t == "aws_secretsmanager_secret_version":
        arn = f"{ARN}:secretsmanager:us-gov-west-1:000000000000:secret:evidence/{rc_['name'].replace('_', '-')}-demo01"
        out = {"id": arn + "|v1", "arn": arn, "secret_id": arn, "version_id": "v1", "version_stages": ["AWSCURRENT"]}
        if rc_["name"] == "sensor_keys":
            newest = "sensor_next" if any(r["name"] == "sensor_next" for r in state) else "sensor"
            keys = sorted((r for r in state if r["type"] == "aws_iam_access_key" and r["name"] == newest and "module_address" not in r),
                          key=lambda r: r["index"])
            out["secret_string"] = json.dumps({r["index"]: {"id": key_id(r), "secret": "invented-secret-" + key_id(r).lower()} for r in keys},
                                              separators=(",", ":"))
        else:
            out["secret_string"] = "invented-report-password"
        return out
    if t == "random_password":
        return {"id": "none", "result": "invented-report-password", "bcrypt_hash": "invented-hash"}
    if t == "kubernetes_deployment_v1":
        return {"id": f"evidence/{rc_['name']}"}
    return {}


def user_of(rc_):
    return rc_["change"]["after"].get("user") or {"sensor": "ingest-", "sensor_next": "evidence-"}[rc_["name"]] + rc_["index"]


def fill(value, unknown):
    """Unknown leaves become null; blocks keep their shape."""
    if unknown is True:
        return None
    if isinstance(unknown, dict) and isinstance(value, dict):
        return {k: fill(value.get(k), unknown.get(k)) for k in {**value, **unknown}}
    if isinstance(unknown, list) and isinstance(value, list):
        return [fill(v, unknown[i] if i < len(unknown) else None) for i, v in enumerate(value)]
    return value


def marks(rc_):
    """Top-level attributes that the plan marks as sensitive. Terraform compares these marks too."""
    m = rc_["change"].get("after_sensitive")
    return m if isinstance(m, dict) else {}


def state_from(first, schemas):
    changes = [r for r in first["resource_changes"] if r["mode"] == "managed"]
    grouped = {}
    for r in changes:
        attrs = {**fill(r["change"]["after"], r["change"]["after_unknown"]), **unknowns(r, changes)}
        if r["type"] == "kubernetes_deployment_v1":
            attrs["metadata"][0].update({"generation": 1, "resource_version": "1", "uid": "00000000-0000-0000-0000-000000000001"})
            attrs["spec"][0]["template"][0]["metadata"][0]["annotations"] = {"evidence/secret-version": "v1"}
            for c in attrs["spec"][0]["template"][0]["spec"][0]["container"]:
                for e in c["env"]:
                    name = {"settings": "sensor-keys", "report": "report-db"}[r["name"]]
                    e["value"] = f"{ARN}:secretsmanager:us-gov-west-1:000000000000:secret:evidence/{name}-demo01"
        key = (r.get("module_address"), r["type"], r["name"], r["provider_name"])
        inst = {"schema_version": schemas[r["provider_name"]]["resource_schemas"][r["type"]]["version"], "attributes": attrs,
                "sensitive_attributes": [[{"type": "get_attr", "value": k}] for k, v in sorted(marks(r).items()) if v is True]}
        if "index" in r:
            inst["index_key"] = r["index"]
        grouped.setdefault(key, []).append(inst)
    resources = []
    for (module, typ, name, provider), instances in grouped.items():
        res = {"mode": "managed", "type": typ, "name": name, "provider": f'provider["{provider}"]', "instances": instances}
        if module:
            res["module"] = module
        resources.append(res)
    return {"version": 4, "terraform_version": first["terraform_version"], "serial": 1,
            "lineage": "00000000-0000-0000-0000-000000000000", "outputs": {}, "resources": resources}


def workspace(name, source, keys=None):
    d = WORK / name
    shutil.copytree(source, d, ignore=shutil.ignore_patterns("next", ".terraform*"))
    if keys:
        shutil.copy(source / "next" / keys, d / "keys.tf")
        if "step" in keys:
            s = d / "settings.tf"
            s.write_text(s.read_text().replace("aws_iam_access_key.sensor :", "aws_iam_access_key.sensor_next :"))
    if source.name == "terraform":
        roster = json.loads(subprocess.check_output(["go", "run", "infra/roster-json.go"], cwd=ROOT))
        lists = {"sensors": [s["Name"] for s in roster if not s["Partner"]],
                 "partner_sensors": [s["Name"] for s in roster if s["Partner"]]}
        (d / "sensors.auto.tfvars.json").write_text(json.dumps(lists))
    tf(d, "init", "-input=false")
    return d


def settled_state(d):
    schemas = json.loads(tf(d, "providers", "schema", "-json"))["provider_schemas"]
    state = d / "terraform.tfstate"
    state.write_text(json.dumps(state_from(plan(d), schemas)))
    left = [r["address"] for r in plan(d)["resource_changes"] if r["change"]["actions"] != ["no-op"]]
    if left:
        show = tf(d, "show", "-no-color", "p.bin")
        sys.exit(f"the starting state is not settled: {left[:5]}\n{show[:6000]}")
    return state


def save(name, p):
    p.pop("timestamp", None)
    p.get("relevant_attributes", []).sort(key=json.dumps)
    out = ROOT / "plans" / f"{name}.plan.json"
    out.write_text(json.dumps(p, indent=1) + "\n")
    kinds = {}
    for r in p["resource_changes"]:
        a = "/".join(r["change"]["actions"])
        kinds[a] = kinds.get(a, 0) + 1
    print(f"{out.name}: {kinds}, {out.stat().st_size // 1024} KB")


main = HERE / "terraform"


def create_before_destroy(start):
    d = workspace("cbd", main, "keys-create-before-destroy.tf")
    shutil.copy(start, d)
    save("rename-create-before-destroy", plan(d, "-var=user_prefix=evidence"))


def safe_steps(start):
    one = workspace("step1", main, "keys-step-1-add.tf")
    shutil.copy(start, one)
    save("safe-step-1-add", plan(one))
    (one / "terraform.tfstate").unlink()
    two = workspace("step2", main, "keys-step-2-remove.tf")
    shutil.copy(settled_state(one), two)
    save("safe-step-2-remove", plan(two))


def report():
    d = workspace("report", HERE / "terraform-report")
    settled_state(d)
    save("rotate-report-password", plan(d, "-var=password_round=2026-2"))


base = workspace("base", main)
start = settled_state(base)
with ThreadPoolExecutor(3) as pool:
    jobs = [pool.submit(create_before_destroy, start), pool.submit(safe_steps, start), pool.submit(report)]
    save("rename-ingest-users", plan(base, "-var=user_prefix=evidence"))
    save("tag-ingest-users", plan(base, '-var=user_tags={"cost-center":"evidence"}'))
    for job in jobs:
        job.result()
shutil.rmtree(WORK)
