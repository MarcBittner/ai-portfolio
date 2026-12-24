"""Record a real `terraform plan` for every setting the page offers. Needs Docker, no AWS account."""

import gzip
import itertools
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from changereview.settings import CHOICES, key, tfvars  # noqa: E402

LOOP = """set -e
terraform init -input=false >/dev/null
terraform fmt -check -diff
terraform validate
for f in vars/*.tfvars.json; do
  n=$(basename $f .tfvars.json)
  terraform plan -input=false -refresh=false -var offline=true -var-file=$f -out=p.bin >/dev/null
  terraform show -json p.bin > out/$n.json
done
chmod -R a+rwX .
"""


def trim(plan: dict) -> dict:
    changes = [{"address": c["address"], "type": c["type"], "change": {"actions": c["change"]["actions"], "after": c["change"]["after"]}} for c in plan["resource_changes"]]
    return {"terraform_version": plan["terraform_version"], "resource_changes": changes}


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for tf in (ROOT / "terraform").glob("*.tf"):
            shutil.copy(tf, work)
        (work / "vars").mkdir()
        (work / "out").mkdir()
        for values in itertools.product(*CHOICES.values()):
            settings = dict(zip(CHOICES, values, strict=True))
            (work / "vars" / f"{key(settings)}.tfvars.json").write_text(json.dumps(tfvars(settings)))
        subprocess.run(["docker", "run", "--rm", "-v", f"{work}:/w", "-w", "/w", "--entrypoint", "sh", "hashicorp/terraform:1.9", "-c", LOOP], check=True)
        plans = {p.stem: trim(json.loads(p.read_text())) for p in sorted((work / "out").glob("*.json"))}
    (ROOT / "src/changereview/plans.json.gz").write_bytes(gzip.compress(json.dumps(plans, sort_keys=True, separators=(",", ":")).encode(), mtime=0))
    print(len(plans), "plans recorded")


if __name__ == "__main__":
    main()
