"""Nothing is dropped silently, and no secret is written."""

import itertools
import json
import shutil
from pathlib import Path

import pytest
import yaml

from movecheck.beanstalk import SAMPLES, load
from movecheck.check import SERVICES, check, static_report
from movecheck.translate import translate

STATUSES = {"carried", "changed", "no counterpart", "a person decides"}
SECRETS = ["mk-demo-scan-7f3a9c41e8", "mk-demo-db-2b8e51d90c", "mk-demo-feed-c04d7a16bf"]


def declared(folder):
    """Every entry the files declare, read without the code under test."""
    found = []
    saved = yaml.safe_load((folder / "saved-config.cfg.yml").read_text())
    for namespace, options in saved["OptionSettings"].items():
        found += [f"{namespace} {name}" for name in options]
    for path in sorted((folder / ".ebextensions").glob("*.config")):
        for key, value in yaml.safe_load(path.read_text()).items():
            if key != "option_settings":
                found += [f"{key} {name}" for name in value]
            elif isinstance(value, list):
                found += [f"{o['namespace']} {o['option_name']}" for o in value]
            else:
                found += [f"{ns} {name}" for ns, options in value.items() for name in options]
    return found


@pytest.mark.parametrize("service", sorted(SERVICES))
def test_every_entry_is_in_the_table(service):
    rows = static_report(service)["rows"]
    listed = {f"{row['group']} {row['name']}" for row in rows}
    assert set(declared(SAMPLES / service)) <= listed
    assert {row["status"] for row in rows} <= STATUSES
    assert len(rows) >= 30
    for row in rows:
        assert row["source"]["line"] > 0 and row["source"]["text"]
        if row["status"] in ("carried", "changed"):
            assert row["became"], row


def test_an_unknown_namespace_and_key_are_left_to_a_person(tmp_path):
    shutil.copytree(SAMPLES / "loan-docs", tmp_path / "x")
    (tmp_path / "x" / ".ebextensions" / "03-more.config").write_text(
        "option_settings:\n  aws:invented:namespace:\n    SomeSwitch: 'on'\n"
        "mystery_section:\n  thing:\n    a: 1\n"
    )
    rows = translate(load(tmp_path / "x"), "loan-docs", []).rows
    for name in ("SomeSwitch", "thing"):
        row = next(r for r in rows if r["name"] == name)
        assert row["status"] == "a person decides"


def test_the_saved_configuration_wins_over_a_configuration_file():
    rows = static_report("loan-docs")["rows"]
    twice = [r for r in rows if r["name"] == "Lending__MaxFilesPerLoan"]
    assert len(twice) == 1
    assert twice[0]["value"] == "10" and twice[0]["source"]["file"] == "saved-config.cfg.yml"
    assert twice[0]["also"][0]["file"] == ".ebextensions/01-environment.config"
    assert "5" in twice[0]["also"][0]["text"]


def test_the_later_of_two_configuration_files_wins(tmp_path):
    shutil.copytree(SAMPLES / "loan-docs", tmp_path / "x")
    (tmp_path / "x" / ".ebextensions" / "03-more.config").write_text(
        "option_settings:\n  aws:elasticbeanstalk:application:environment:\n    Lending__ScanQueueUrl: later\n"
    )
    row = next(r for r in translate(load(tmp_path / "x"), "loan-docs", []).rows
               if r["name"] == "Lending__ScanQueueUrl")
    assert row["source"]["file"] == ".ebextensions/03-more.config" and row["also"]


@pytest.mark.parametrize("service", sorted(SERVICES))
def test_no_secret_value_appears_in_anything_written(service):
    fixes = list(SERVICES[service]["fixes"])
    for report in (check(service), check(service, fixes=fixes)):
        text = json.dumps(report)
        assert not [s for s in SECRETS if s in text]


def test_the_role_may_read_one_secret_only():
    for service in SERVICES:
        terraform = static_report(service)["files"]["infra/main.tf"]
        assert terraform.count("secretsmanager:GetSecretValue") == 1
        assert 'resources = [data.aws_secretsmanager_secret.app.arn]' in terraform
        assert "aws_eks_pod_identity_association" in terraform


def all_variants():
    for service, spec in SERVICES.items():
        for n in range(len(spec["fixes"]) + 1):
            for fixes in itertools.combinations(spec["fixes"], n):
                yield service, list(fixes)


def test_every_generated_manifest_passes_the_schema_validator():
    from movecheck.validate import kubeconform

    for service, fixes in all_variants():
        files = static_report(service, fixes)["files"]
        result = kubeconform(files)
        assert result["ran"] and result["ok"] and result["valid"] >= 7, (service, fixes, result)


def test_the_schema_validator_rejects_a_wrong_manifest():
    from movecheck.validate import kubeconform

    files = static_report("loan-docs")["files"]
    files["k8s/hpa.yaml"] = files["k8s/hpa.yaml"].replace("maxReplicas", "maxReplica")
    assert kubeconform(files)["ok"] is False


def test_every_terraform_module_passes_terraform_validate():
    from movecheck.validate import terraform_validate

    if not shutil.which("terraform"):
        pytest.skip("terraform is not installed here; the image build runs this")
    modules = {static_report(s, f)["files"]["infra/main.tf"] for s, f in all_variants()}
    assert terraform_validate(sorted(modules)) == []


def test_the_page_can_say_validated_for_every_module_it_shows():
    """Runs inside the image, where the build wrote the list of modules that passed."""
    from movecheck.validate import was_validated
    from movecheck.validate_all import modules

    if not Path("/app/validated-modules.txt").is_file():
        pytest.skip("the list is written by the image build")
    assert all(was_validated(module) for module in modules())


def test_the_pipeline_file_is_yaml_and_runs_the_check():
    text = static_report("rate-import")["files"]["azure-pipelines.yml"]
    assert yaml.safe_load(text)["stages"]
    assert "python -m movecheck check rate-import" in text
