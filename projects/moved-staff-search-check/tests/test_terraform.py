import shutil
import subprocess
from pathlib import Path

import pytest

TF = Path(__file__).resolve().parents[1] / "terraform"


def test_the_data_store_is_created_access_controlled():
    text = (TF / "main.tf").read_text()
    assert 'resource "google_discovery_engine_data_store"' in text
    assert "acl_enabled" in text and "google_discovery_engine_acl_config" in text


@pytest.mark.skipif(not shutil.which("terraform"), reason="terraform is not installed")
def test_terraform_validate(tmp_path):
    shutil.copy(TF / "main.tf", tmp_path)
    lock = TF / ".terraform.lock.hcl"
    if lock.exists():
        shutil.copy(lock, tmp_path)
    init = subprocess.run(["terraform", "init", "-backend=false", "-input=false"], cwd=tmp_path, capture_output=True, check=False)
    if init.returncode:
        pytest.skip("the provider could not be downloaded")
    done = subprocess.run(["terraform", "validate"], cwd=tmp_path, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
