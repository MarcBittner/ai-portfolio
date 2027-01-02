"""Checks the files each choice gives, with Terraform's own validate and a simulated provider, and with
Ansible's syntax check. Writes what ran, and the files' fingerprints, to checked/record.json.

    TERRAFORM=/path/terraform MIRROR=/path/mirror ANSIBLE=/path/ansible-playbook python data/check_files.py
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from tenantstops import files
from tenantstops.finder import find
from tenantstops.made_up import build
from tenantstops.order import best_order, old_accounts


def run(cmd: list[str], where: Path) -> str:
    quiet = {**os.environ, "CHECKPOINT_DISABLE": "1"}
    done = subprocess.run(cmd, cwd=where, env=quiet, capture_output=True, text=True, timeout=280, check=False)
    out = re.sub(r"\x1b\[[0-9;]*m", "", done.stdout + done.stderr).strip()
    if done.returncode:
        raise SystemExit(f"{' '.join(cmd)}\n{out}")
    return out


def tftest(text: str) -> str:
    """One plan against simulated providers that holds every role assignment to what was written."""
    out = 'mock_provider "azurerm" {}\nmock_provider "azuread" {}\n\nrun "plan" {\n  command = plan\n'
    pattern = r'resource "azurerm_role_assignment" "(\w+)" \{\n  scope +=.*\n  role_definition_(name|id) +='
    for label, how in re.findall(pattern, text):
        check = (f'azurerm_role_assignment.{label}.role_definition_name != "Owner"' if how == "name" else
                 f'azurerm_role_assignment.{label}.principal_type == "Group" || '
                 f'azurerm_role_assignment.{label}.principal_type == "ServicePrincipal"')
        out += f'\n  assert {{\n    condition     = {check}\n    error_message = "{label}"\n  }}\n'
    return out + "}\n"


def main() -> None:
    terraform, ansible, mirror = os.environ["TERRAFORM"], os.environ["ANSIBLE"], os.environ["MIRROR"]
    exports = build().dump()
    record = {"date": datetime.now(UTC).date().isoformat(), "providers": files.VERSIONS,
              "terraform": run([terraform, "version"], Path.cwd()).splitlines()[0],
              "ansible": run([ansible, "--version"], Path.cwd()).splitlines()[0], "files": {}, "output": {}}
    for account in old_accounts(exports):
        day = best_order(exports, account)["earliest"]
        docs = files.build(exports, find(exports, account, saturday=day))
        with tempfile.TemporaryDirectory() as tmp:
            where = Path(tmp)
            for name, doc in docs.items():
                (where / name).write_text(doc.text)
                record["files"][f"{account}/{name}"] = hashlib.sha256(doc.text.encode()).hexdigest()
            (where / "plan.tftest.hcl").write_text(tftest(docs["main.tf"].text))
            run([terraform, "fmt", "-check", "-diff", "main.tf"], where)
            run([terraform, "init", "-input=false", "-no-color", f"-plugin-dir={mirror}"], where)
            lines = ["terraform fmt -check: no change",
                     run([terraform, "validate", "-no-color"], where),
                     run([terraform, "test", "-no-color"], where)]
            if "play.yml" in docs:
                (where / "hosts").write_text("fin_print_02\n")
                run([ansible, "-i", "hosts", "--syntax-check", "play.yml"], where)
                lines.append("ansible-playbook --syntax-check: passed")
            yaml.safe_load(docs["move-to-main.yml"].text)
            lines.append("move-to-main.yml: read by a YAML reader only")
            record["output"][account] = "\n".join(lines)
        print(account, "checked")
    target = Path(__file__).parents[1] / "src/tenantstops/checked/record.json"
    target.write_text(json.dumps(record, indent=1) + "\n")


if __name__ == "__main__":
    main()
