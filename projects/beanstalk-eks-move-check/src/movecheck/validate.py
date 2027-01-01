"""The outside checks on the generated files: kubeconform and terraform validate."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def kubeconform(files):
    binary, schemas = shutil.which("kubeconform"), os.environ.get("K8S_SCHEMAS", "/app/schemas")
    if not binary or not Path(schemas).is_dir():
        return {"ran": False}
    with tempfile.TemporaryDirectory() as folder:
        for name, text in files.items():
            if name.startswith("k8s/"):
                (Path(folder) / Path(name).name).write_text(text)
        done = subprocess.run(
            [binary, "-strict", "-summary", "-output", "json", "-schema-location",
             schemas + "/{{.ResourceKind}}{{.KindSuffix}}.json", folder],
            capture_output=True, text=True, timeout=60, check=False)
    result = json.loads(done.stdout)
    summary = result["summary"]
    return {"ran": True, "ok": done.returncode == 0 and not summary.get("skipped"),
            "valid": summary["valid"], "invalid": summary["invalid"] + summary["errors"],
            "messages": [r.get("msg", "") for r in result.get("resources") or []
                         if r.get("status") != "statusValid"]}


def digest(module):
    return hashlib.sha256(module.encode()).hexdigest()


def terraform_validate(modules):
    """Errors for the modules that do not validate. One init, then the same provider for each."""
    errors = []
    with tempfile.TemporaryDirectory() as base:
        first = Path(base) / "0"
        for number, module in enumerate(modules):
            folder = Path(base) / str(number)
            folder.mkdir()
            (folder / "main.tf").write_text(module)
            if number:
                (folder / ".terraform").symlink_to(first / ".terraform")
                shutil.copy(first / ".terraform.lock.hcl", folder)
            else:
                subprocess.run(["terraform", "init", "-backend=false", "-input=false", "-no-color"],
                               cwd=folder, check=True, capture_output=True, timeout=600)
            done = subprocess.run(["terraform", "validate", "-no-color"], cwd=folder,
                                  capture_output=True, text=True, timeout=120, check=False)
            if done.returncode:
                errors.append(done.stdout + done.stderr)
    return errors


def was_validated(module):
    listed = Path(os.environ.get("TF_VALIDATED", "/app/validated-modules.txt"))
    return listed.is_file() and digest(module) in listed.read_text().split()
