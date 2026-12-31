"""Real `terraform plan` + `show -json` for every version, without a Google account.

The "already applied" state is built from a plan of the base file, then each version is planned
against it with -refresh=false, so nothing is read from or written to Google.
Usage: TERRAFORM=/path/to/terraform python3 scripts/make_plans.py
"""
import json
import os
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
TF, OUT = ROOT / "terraform", ROOT / "app/data/plans"
BIN = os.environ.get("TERRAFORM", "terraform")


def tf(cwd, *args):
    return subprocess.run([BIN, *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def plan(cwd, main):
    shutil.copy(main, cwd / "main.tf")
    tf(cwd, "plan", "-refresh=false", "-input=false", "-out=plan.bin")
    return json.loads(tf(cwd, "show", "-json", "plan.bin"))


def state_from(base_plan, schemas):
    types = schemas["provider_schemas"]["registry.terraform.io/hashicorp/google"]["resource_schemas"]
    resources = []
    for r in base_plan["planned_values"]["root_module"]["resources"]:
        values = dict(r["values"])
        values["id"] = f"{r['type']}/{r['name']}"
        if r["type"] == "google_storage_bucket_iam_member":
            values["bucket"] = "example-class-recordings"
        if r["type"] == "google_compute_firewall":
            values["destination_ranges"] = []
        resources.append(
            {
                "mode": "managed",
                "type": r["type"],
                "name": r["name"],
                "provider": 'provider["registry.terraform.io/hashicorp/google"]',
                "instances": [{"schema_version": types[r["type"]]["version"], "attributes": values}],
            }
        )
    return {"version": 4, "terraform_version": base_plan["terraform_version"], "serial": 1,
            "lineage": "00000000-0000-0000-0000-000000000001", "outputs": {}, "resources": resources}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        cwd = pathlib.Path(tmp)
        shutil.copy(TF / "provider.tf", cwd)
        shutil.copy(TF / "base/main.tf", cwd)
        tf(cwd, "init", "-input=false")
        schemas = json.loads(tf(cwd, "providers", "schema", "-json"))
        state = state_from(plan(cwd, TF / "base/main.tf"), schemas)
        (cwd / "terraform.tfstate").write_text(json.dumps(state))
        for src in sorted(TF.glob("prs/*/*.tf")):
            out = OUT / f"{src.parent.name}.{src.stem}.json"
            out.write_text(json.dumps(plan(cwd, src), separators=(",", ":")) + "\n")
            changes = json.loads(out.read_text())["resource_changes"]
            print(out.name, [(c["address"], c["change"]["actions"]) for c in changes if c["change"]["actions"] != ["no-op"]])


if __name__ == "__main__":
    main()
