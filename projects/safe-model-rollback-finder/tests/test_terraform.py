"""The image rule is a real Terraform file. Format is checked where Terraform is installed,
and it is validated where the provider can be fetched."""

import shutil
import subprocess
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parents[1] / "terraform"
terraform = shutil.which("terraform")


def run(*args, cwd):
    return subprocess.run([terraform, *args], check=False, cwd=cwd, capture_output=True, text=True, timeout=240)


@pytest.mark.skipif(not terraform, reason="terraform is not installed")
def test_format():
    assert run("fmt", "-check", cwd=FOLDER).returncode == 0


@pytest.mark.skipif(not terraform, reason="terraform is not installed")
def test_validate(tmp_path):
    shutil.copy(FOLDER / "serving.tf", tmp_path)
    if run("init", "-backend=false", "-input=false", cwd=tmp_path).returncode:
        pytest.skip("the provider cannot be fetched from here")
    done = run("validate", cwd=tmp_path)
    assert done.returncode == 0, done.stderr
