"""Writes the two sample plans with the real terraform and AWS provider. No account is contacted.

python lab/make_plans.py --terraform FILE --mirror DIR --work DIR --out src/noderoll/samples
"""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

OLD = {"release_version": "1.34.1-20251120", "instance_type": "r6i.2xlarge"}
PLANS = {"plan-ami.json": {**OLD, "release_version": "1.34.2-20251209"},
         "plan-replace.json": {**OLD, "instance_type": "r7i.2xlarge"}}
ZONES = {"1a": "subnet-0a11", "1b": "subnet-0b22", "1c": "subnet-0c33"}


def state() -> dict:
    def attributes(key: str, subnet: str) -> dict:
        arn = f"arn:aws:eks:us-east-1:111122223333:nodegroup/streams/kafka-{key}/aa11"
        return {
            "ami_type": "AL2023_x86_64_STANDARD", "arn": arn, "capacity_type": "ON_DEMAND", "cluster_name": "streams",
            "disk_size": 20, "force_update_version": None, "id": f"streams:kafka-{key}",
            "instance_types": [OLD["instance_type"]], "labels": {}, "launch_template": [],
            "node_group_name": f"kafka-{key}", "node_group_name_prefix": "", "node_repair_config": [],
            "node_role_arn": "arn:aws:iam::111122223333:role/streams-node", "region": "us-east-1",
            "release_version": OLD["release_version"], "remote_access": [], "resources": [],
            "scaling_config": [{"desired_size": 2, "max_size": 3, "min_size": 2}], "status": "ACTIVE",
            "subnet_ids": [subnet], "tags": None, "tags_all": {}, "timeouts": None,
            "taint": [{"effect": "NO_SCHEDULE", "key": "dedicated", "value": "kafka"}],
            "update_config": [{"max_unavailable": 1, "max_unavailable_percentage": 0, "update_strategy": "DEFAULT"}],
            "version": "1.34"}
    return {"version": 4, "terraform_version": "1.13.3", "serial": 1, "lineage": "lab", "outputs": {}, "resources": [{
        "mode": "managed", "type": "aws_eks_node_group", "name": "kafka",
        "provider": 'provider["registry.terraform.io/hashicorp/aws"]',
        "instances": [{"index_key": k, "schema_version": 0, "attributes": attributes(k, s)} for k, s in ZONES.items()]}]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("terraform", "mirror", "work", "out"):
        p.add_argument(f"--{name}", type=Path, required=True)
    a = p.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    shutil.copy(Path(__file__).parent / "terraform/main.tf", a.work)
    (a.work / "terraform.tfstate").write_text(json.dumps(state()))

    def terraform(*args: str) -> str:
        r = subprocess.run([a.terraform.resolve(), *args], cwd=a.work, capture_output=True, text=True, check=False)
        if r.returncode:
            raise SystemExit(r.stderr)
        return r.stdout

    terraform("init", "-input=false", f"-plugin-dir={a.mirror.resolve()}")
    for name, values in PLANS.items():
        terraform("plan", "-refresh=false", "-input=false", "-out=one.tfplan", *(f"-var={k}={v}" for k, v in values.items()))
        (a.out / name).write_text(json.dumps(json.loads(terraform("show", "-json", "one.tfplan")), indent=1) + "\n")


if __name__ == "__main__":
    main()
