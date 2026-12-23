import io
import subprocess
import zipfile

import pytest
import yaml
from fastapi.testclient import TestClient

from kitdesk import bundle
from kitdesk.api import app
from kitdesk.data import KITS
from kitdesk.diagnose import diagnose
from kitdesk.plan import plan
from kitdesk.rehearse import rehearse

client = TestClient(app)
ALL = [k["id"] for k in KITS]


def fix_all(kit_id):
    fixes = []
    while True:
        offered = [c["fix"] for c in plan(kit_id, fixes)["checks"] if not c["ok"] and c["fix"]]
        if not offered:
            return fixes
        fixes.append(offered[0])


@pytest.mark.parametrize("kit_id", ALL)
def test_offered_fixes_lead_to_a_working_update(kit_id):
    assert not plan(kit_id, [])["ready"]
    fixes = fix_all(kit_id)
    assert plan(kit_id, fixes)["ready"]
    assert rehearse(kit_id, fixes)["ok"]


@pytest.mark.parametrize("kit_id", ALL)
def test_unfixed_update_rolls_back_and_is_diagnosed(kit_id):
    run = rehearse(kit_id, [])
    assert not run["ok"] and run["running"] == run["from"]
    assert diagnose("\n".join(run["log"]))


def test_images_already_on_the_kit_are_not_carried():
    names = [i["name"] for i in plan("CC-01", [])["images"]]
    assert "redis" not in names and "map-ui" not in names


@pytest.mark.parametrize("kit_id", ALL)
def test_bundle_is_consistent_and_scripts_parse(kit_id, tmp_path):
    fixes = fix_all(kit_id)
    z = zipfile.ZipFile(io.BytesIO(bundle.zipped(kit_id, fixes)))
    z.extractall(tmp_path)
    subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=tmp_path, check=True, capture_output=True)
    for script in ("pack.sh", "deploy.sh"):
        subprocess.run(["bash", "-n", script], cwd=tmp_path, check=True)
    for f in (tmp_path / "manifests").iterdir():
        for doc in yaml.safe_load_all(f.read_text()):
            assert doc["apiVersion"] != "autoscaling/v2beta2"
    assert "docker.io" not in (tmp_path / "images.txt").read_text()


def test_bundle_leaves_out_the_dropped_service():
    assert "manifests/video-tiler.yaml" not in bundle.files("DL-07", ["drop-tiler"])


@pytest.mark.parametrize("line,word", [
    ("dial tcp 10.0.0.4:5432: connect: connection refused", "listening"),
    ("x509: certificate signed by unknown authority", "Certificate"),
    ("Last State: Terminated Reason: OOMKilled", "memory"),
])
def test_diagnose(line, word):
    assert word in diagnose(line)[0]["cause"]


def test_diagnose_admits_no_match():
    assert diagnose("all good") == []


def test_http():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Fielded kit update desk" in client.get("/").text
    assert client.post("/api/plan", json={"kit": "nope"}).status_code == 404
    assert "NOT COMPLETE" in client.post("/api/record", json={"kit": "MS-02"}).text
    assert client.post("/api/bundle", json={"kit": "MS-02"}).headers["content-type"] == "application/zip"
