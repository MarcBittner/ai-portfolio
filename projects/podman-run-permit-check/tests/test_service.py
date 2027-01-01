import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from runpermit import form, rules, samples, service


def passing(sample):
    current = sample["form"]
    while left := rules.check(form.read(current)):
        current = next(r["mend"] for r in left if r["mend"])
    return form.read(current)


def test_the_generator_is_there():
    assert service.quadlet_path(), "set QUADLET_BIN to Podman's quadlet program"


@pytest.mark.parametrize("sample", samples.SAMPLES, ids=lambda s: s["id"])
def test_podman_reads_the_service_file_and_writes_a_unit(sample):
    req = passing(sample)
    unit, error = service.generate(req.name, service.container_file(req))
    assert error is None
    assert "ExecStart=/usr/bin/podman run" in unit
    assert f"SourcePath=/home/svc-{req.name}/.config/containers/systemd/{req.name}.container" in unit
    assert "--read-only" in unit and "--cap-drop all" in unit


def test_podman_refusing_a_file_is_passed_on():
    unit, error = service.generate("x", "[Container]\nImage=registry.corp.example/a/b\nMemory=1g\n")
    assert unit is None
    assert "unsupported key 'Memory'" in error
    assert "/tmp" not in error


def test_a_temp_folder_behind_a_link_does_not_show(tmp_path, monkeypatch):
    (tmp_path / "real").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "real")
    monkeypatch.setattr(service.tempfile, "tempdir", str(tmp_path / "link"))
    req = passing(samples.SAMPLES[0])
    unit, error = service.generate(req.name, service.container_file(req))
    assert error is None and str(tmp_path) not in unit


def test_without_the_generator_nothing_passes(monkeypatch):
    monkeypatch.setattr(service, "quadlet_path", lambda: None)
    unit, error = service.generate("x", "[Container]\nImage=a\n")
    assert unit is None and "not installed" in error


def test_a_plain_password_never_reaches_a_file():
    payments = next(s for s in samples.SAMPLES if "secret" in [r["rule"] for r in rules.check(
        form.read(s["form"]))])
    plain = form.read(payments["form"]).passwords[0].value
    req = passing(payments)
    assert plain not in service.container_file(req) + service.playbook(req)


@pytest.mark.parametrize("sample", samples.SAMPLES, ids=lambda s: s["id"])
def test_ansible_accepts_the_playbook(sample, tmp_path):
    req = passing(sample)
    text = service.playbook(req)
    (tmp_path / "put.yml").write_text(text)
    ansible = shutil.which("ansible-playbook") or str(Path(sys.executable).parent / "ansible-playbook")
    done = subprocess.run([ansible, "--syntax-check", "-i", "localhost,", "put.yml"], cwd=tmp_path,
                          capture_output=True, text=True, check=False, env={**os.environ, "ANSIBLE_LOCAL_TEMP": str(tmp_path)})
    assert done.returncode == 0, done.stderr
    copy = next(t for t in yaml.safe_load(text)[0]["tasks"] if "ansible.builtin.copy" in t)
    assert copy["ansible.builtin.copy"]["content"] == service.container_file(req)
