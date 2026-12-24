"""Records the sample: runs real Terraform and Terragrunt on this estate against a local AWS emulator.

Needs terraform 1.9.8, terragrunt 0.67.16, AWS provider 5.70.0 and `pip install 'moto[server]' python-hcl2`.
Run from the project folder: PYTHONPATH=src python estate/record.py <work folder>
No AWS account is used. Plans are trimmed to the parts the app reads; nothing in them is edited except the
address of the emulator, which is written as the public SQS address.
"""

import json
import logging
import os
import random
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ["MOTO_IAM_LOAD_MANAGED_POLICIES"] = "true"

from moto.rds import models as rds  # noqa: E402
from moto.server import ThreadedMotoServer  # noqa: E402

from bumpdesk import estate as estates  # noqa: E402
from bumpdesk.gate import Decision, analyse  # noqa: E402
from bumpdesk.package import moved_block  # noqa: E402

HERE = Path(__file__).parent
SAMPLE = HERE.parent / "src/bumpdesk/sample"
KEEP = ("format_version", "terraform_version", "variables", "resource_changes", "output_changes", "configuration",
        "errored", "complete")
ENV = os.environ | {
    "AWS_ENDPOINT_URL": "http://127.0.0.1:5000", "AWS_ACCESS_KEY_ID": "test", "AWS_SECRET_ACCESS_KEY": "test",
    "AWS_REGION": "us-east-1", "TERRAGRUNT_NON_INTERACTIVE": "true", "CHECKPOINT_DISABLE": "1",
    "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1",
}


def unique_database_ids() -> None:
    """The emulator gives every database the same resource id, and the provider looks databases up by it."""
    init, describe = rds.DBInstance.__init__, rds.RDSBackend.describe_db_instances

    def new_init(self, *args, **kwargs):
        init(self, *args, **kwargs)
        self.dbi_resource_id = "db-" + "".join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567", k=26))

    def new_describe(self, db_instance_identifier=None, filters=None):
        if (db_instance_identifier or "").startswith("db-"):
            filters, db_instance_identifier = {"dbi-resource-id": [db_instance_identifier]}, None
        return describe(self, db_instance_identifier, filters)

    rds.DBInstance.__init__, rds.RDSBackend.describe_db_instances = new_init, new_describe


def run(folder: Path, *command: str) -> str:
    done = subprocess.run(["terragrunt", *command], cwd=folder, env=ENV, capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"{folder}: {' '.join(command)}\n{done.stderr[-3000:]}")
    return done.stdout


def plan(tree: Path, unit: str) -> str:
    folder = tree / "live" / unit
    run(folder, "plan", f"-out={folder}/release.bin")
    text = run(folder, "show", "-json", f"{folder}/release.bin")
    text = text.replace("http://127.0.0.1:5000", "https://sqs.us-east-1.amazonaws.com")
    raw = json.loads(text)
    return json.dumps({k: raw[k] for k in KEEP if k in raw}, indent=1) + "\n"


def each(units, work) -> dict:
    # Units that read the same dependency lock each other out, so only the first wave runs side by side.
    alone = any('dependency "' in (HERE / "live-v2" / u / "terragrunt.hcl").read_text() for u in units)
    with ThreadPoolExecutor(1 if alone else 4) as pool:
        return dict(zip(units, pool.map(work, units), strict=True))


def main(work: Path) -> None:
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    unique_database_ids()
    ThreadedMotoServer(port=5000).start()
    shutil.rmtree(work, ignore_errors=True)
    old = work / "old"
    shutil.copytree(HERE / "catalog", old / "catalog")
    shutil.copy(HERE / "root.hcl", old)
    shutil.copytree(HERE / "live-v1", old / "live")
    subprocess.run(["git", "init", "-q", old], check=True)
    run(old / "live/prod", "run-all", "apply", "-auto-approve")
    print("old version applied", flush=True)

    shutil.rmtree(SAMPLE, ignore_errors=True)
    new = work / "new"
    shutil.copytree(old, new, ignore=shutil.ignore_patterns(".terragrunt-cache"))
    files = {}
    for path in sorted((HERE / "live-v2").rglob("terragrunt.hcl")):
        unit = str(path.parent.relative_to(HERE / "live-v2"))
        shutil.copy(path, new / "live" / unit)
        files[f"{unit}/terragrunt.hcl"] = path.read_text()
    units = sorted({str(Path(p).parent) for p in files})
    for unit, text in each(units, lambda u: plan(new, u)).items():
        files[f"{unit}/tfplan.json"] = text
    for path, text in files.items():
        (SAMPLE / "first" / path).parent.mkdir(parents=True, exist_ok=True)
        (SAMPLE / "first" / path).write_text(text)
    print("first plans recorded", flush=True)

    primary, secondary = "aws_kms_key.primary", "aws_kms_key.secondary"
    keys = ('aws_kms_key.this["database"]', 'aws_kms_key.this["queues"]')
    pin = "module.postgres.aws_db_instance.main storage_encrypted"
    replay(new, work / "swapped", files, Decision(pairs=dict(zip(keys, (primary, secondary), strict=True))), None, 2)
    replay(new, work / "right", files, Decision(pairs=dict(zip(keys, (secondary, primary), strict=True))), pin, 3)
    rollback(work)


def replay(start: Path, tree: Path, files: dict, keys: Decision, pin: str | None, waves: int) -> None:
    shutil.copytree(start, tree, ignore=shutil.ignore_patterns(".terragrunt-cache"))
    decisions = {"prod/keys": keys, "prod/audit-db": Decision(pins=[pin] if pin else [])}
    sample = estates.load(files)
    result = analyse(sample, decisions, {}, lambda *_: None)
    for number, wave in enumerate(sample.waves[:waves], 1):
        for unit in wave:
            hcl = tree / "live" / unit / "terragrunt.hcl"
            text = files[f"{unit}/terragrunt.hcl"]
            pins = result["units"][unit]["pins"]
            if pins:
                extra = "".join(f"  {k} = {json.dumps(v)}\n" for k, v in pins.items())
                text = text.replace("inputs = {\n", "inputs = {\n" + extra)
            hcl.write_text(text + "\n" + moved_block(result["units"][unit]["moves"]))
        for unit, text in each(wave, lambda u: plan(tree, u)).items():
            out = SAMPLE / "replan" / f"{Path(unit).name}.{result['units'][unit]['fingerprint']}.json"
            out.parent.mkdir(exist_ok=True)
            out.write_text(text)
            print(tree.name, unit, summary(text), flush=True)
        if number < waves:
            each(wave, lambda u: run(tree / "live" / u, "apply", "-auto-approve"))


def rollback(work: Path) -> None:
    """The way back in the package: old module, reversed moves, and no deletion in the plan."""
    raw = estates.load({str(p.relative_to(SAMPLE / "first")): p.read_text() for p in (SAMPLE / "first").rglob("*.*")})
    network = analyse(raw, {}, {}, lambda *_: None)["units"]["prod/network"]
    hcl = work / "right/live/prod/network/terragrunt.hcl"
    hcl.write_text((HERE / "live-v1/prod/network/terragrunt.hcl").read_text() + "\n"
                   + moved_block(network["moves"], reverse=True))
    print("way back", summary(plan(work / "right", "prod/network")), flush=True)


def summary(text: str) -> dict:
    actions: dict[str, int] = {}
    for change in json.loads(text)["resource_changes"]:
        name = "/".join(change["change"]["actions"])
        actions[name] = actions.get(name, 0) + 1
    return actions


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
