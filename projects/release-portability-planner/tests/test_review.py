"""Faults found with releases other than the sample."""
import json

import pytest
import yaml
from test_api import client, post, question, unzip

from portability.checks import check
from portability.fixes import repair, routine
from portability.load import load_release

WORKER = "name: export-worker\n  annotations:\n"


def test_empty_yaml_values_are_read_as_absent(ask):
    text = ask["release"].replace("metadata: {labels: {app: catalog-api}}", "metadata: {annotations: , labels: {app: x}}")
    text = text.replace("  replicas: 3\n  selector: {matchLabels: {app: catalog-api}}",
                        "  replicas:\n  selector: {matchLabels: {app: catalog-api}}")
    got = post(ask, release=text)
    assert got.status_code == 200, got.text
    assert len(got.json()["opened"]) == 5


@pytest.mark.parametrize(("old", "new"), [
    ("metadata: {labels: {app: catalog-api}}", "metadata: 3"),
    ("metadata: {labels: {app: catalog-api}}", "metadata: {labels: [a]}"),
    ("accessModes: [ReadWriteMany]", "accessModes: [{a: 1}]"),
    ("# Data catalog 5.2", "apiVersion: v1\nkind: PersistentVolumeClaim\nmetadata: {name: x}\nspec:\n---\n# Data"),
    ("# Data catalog 5.2", "apiVersion: networking.k8s.io/v1\nkind: Ingress\nmetadata: {name: x}\n---\n# Data"),
])
def test_wrong_types_are_explained(ask, old, new):
    got = client.post("/api/plan", json={**ask, "release": ask["release"].replace(old, new)})
    assert got.status_code == 422 and got.json()["errors"][0]


def test_api_whose_fields_changed_is_no_routine_patch(sites):
    old = """
apiVersion: networking.k8s.io/v1beta1
kind: Ingress
metadata: {name: web}
spec: {ingressClassName: nginx, rules: [{http: {paths: [{path: /, backend: {serviceName: web, servicePort: 80}}]}}]}
"""
    docs, site = load_release(old), sites["Meridian Bank"]
    f = next(f for f in check(docs, site) if f.kind == "api")
    assert routine(docs, site, f) is None


def test_azure_label_keeps_the_annotations_of_the_pod(sites):
    text = """
apiVersion: v1
kind: ServiceAccount
metadata: {name: a, annotations: {azure.workload.identity/client-id: x}}
---
apiVersion: batch/v1
kind: Job
metadata: {name: j}
spec:
  template:
    metadata: {annotations: {keep: "yes"}}
    spec: {serviceAccountName: a, containers: [{name: c, image: registry.catalog.example/c:1}]}
"""
    docs, _, left = repair(load_release(text), sites["Alder Insurance"], {"identity"})
    assert left == []
    assert docs[1]["spec"]["template"]["metadata"]["annotations"] == {"keep": "yes"}


@pytest.fixture
def two(ask):
    """One workload with two open decisions; the patch for the first moves the place of the second."""
    ask["release"] = ask["release"].replace(
        WORKER, WORKER + "    install.example/off-switch: HINTS=off removes HINT_URL\n").replace(
        "- {name: EXPORT_STORE, value: files}",
        "- {name: HINT_URL, value: 'https://hints.example/v1'}\n            - {name: EXPORT_STORE, value: files}")
    ask["days"] = 100
    return ask


def test_second_decision_builds_on_the_first(two):
    ok = []
    for subject in ("HINT_URL", "exports"):
        q = question(two, "National Archive", subject)
        got = post(two, "propose", approvals=ok, **q).json()
        assert got["ok"], got
        ok.append({**q, "patches": got["patches"], "by": got["by"]})
    got = post(two, approvals=ok).json()
    assert got["dropped"] == [] and "National Archive" in got["opened"]


def test_record_lists_only_approvals_that_count(ask):
    q = question(ask, "National Archive", "exports")
    ok = {**q, "patches": post(ask, "propose", **q).json()["patches"], "by": "fixed recipe"}
    stale = {**ok, "finding": "shared|Deployment/export-worker|gone"}
    record = json.loads(unzip(post(ask, "overlays", days=100, approvals=[ok, stale]))["change-record.json"])
    assert [a["problem"] for a in record["approved_by_a_person"]] == [q["finding"]]
    assert len(record["approvals_not_counted"]) == 1


def test_what_the_checks_cannot_see_is_named_on_the_page_and_in_the_record(ask):
    bank = next(s for s in post(ask).json()["sites"] if s["name"] == "Meridian Bank")
    confirm = {f["kind"]: f["confirm"] for f in bank["findings"]}
    assert "Copy the image" in confirm["image"] and "without root" in confirm["security"]
    record = json.loads(unzip(post(ask, "overlays", days=12.5))["change-record.json"])
    bank = next(s for s in record["sites"] if s["site"] == "Meridian Bank")
    assert any("without root" in line for line in bank["confirm_at_the_site"])


def test_patches_in_an_overlay_are_readable_lines(ask):
    text = post(ask, "overlay-text", site="Shared cloud EU").json()["text"]
    assert "\\n" not in text and "patch: |" in text
    assert yaml.safe_load(yaml.safe_load(text)["patches"][0]["patch"])


