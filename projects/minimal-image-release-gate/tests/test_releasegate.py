import gzip
import hashlib

import pytest
from fastapi.testclient import TestClient

from releasegate.__main__ import main
from releasegate.app import app, portfolio
from releasegate.build import DefinitionError, build, parse
from releasegate.catalog import ARCHIVE, DEFINITIONS
from releasegate.versions import compare

VERSIONS = {name: entry["version"] for name, entry in ARCHIVE.items()}
client = TestClient(app)


@pytest.fixture(autouse=True)
def reset():
    portfolio.reset()


@pytest.mark.parametrize("older,newer", [
    ("1.0~rc1", "1.0"), ("3.0.13-0ubuntu3.4", "3.0.13-0ubuntu3.5"), ("1.9", "1.10"), ("9.0", "1:1.0"),
    ("2.6.1-2ubuntu0.1", "2.6.1-2ubuntu0.3"), ("1.0", "1.0a"),
])
def test_debian_version_order(older, newer):
    assert compare(older, newer) == -1
    assert compare(newer, older) == 1
    assert compare(older, older) == 0


def test_build_is_reproducible_and_digests_match_blobs():
    definition = parse(DEFINITIONS["nginx"])
    first, second = build(definition, VERSIONS), build(definition, VERSIONS)
    assert first["digest"] == second["digest"]
    for digest, blob in first["blobs"].items():
        assert digest == "sha256:" + hashlib.sha256(blob).hexdigest()
    built = first["platforms"]["arm64"]
    config = first["blobs"][built["manifest"]["config"]["digest"]]
    assert hashlib.sha256(gzip.decompress(built["layer"])).hexdigest().encode() in config


def rows():
    return {i["name"]: i for i in client.get("/api/portfolio").json()["images"]}


def test_upstream_fix_marks_images_for_rebuild():
    assert {n for n, r in rows().items() if r["state"] == "rebuild needed"} == {"nginx", "redis", "python"}
    assert rows()["valkey-cache"]["state"] == "up to date"
    assert rows()["fluent-bit"]["state"] == "blocked"


def test_rebuild_then_promote_keeps_the_digest_and_allows_retiring_the_old_one():
    old = rows()["nginx"]["stable"]
    assert client.post("/api/rebuild-affected").json()["rebuilt"] == ["nginx", "redis", "python"]
    candidate = rows()["nginx"]["candidate"]
    assert candidate != old
    assert client.post("/api/images/nginx/retire", json={"digest": old}).status_code == 409
    promoted = client.post("/api/images/nginx/promote").json()
    assert promoted["stable"] == candidate and promoted["state"] == "up to date"
    retired = client.post("/api/images/nginx/retire", json={"digest": old}).json()
    assert retired["superseded"] == [{"digest": old, "retired": True}]
    assert client.get("/api/images/nginx/provenance").json()["signature"]


def test_blocked_image_is_refused_then_passes_once_hardened():
    detail = client.get("/api/images/fluent-bit").json()
    failed = {c["id"] for c in detail["checks"] if not c["ok"]}
    assert failed == {"no-shell", "no-setuid", "non-root", "size-budget"}
    assert client.post("/api/images/fluent-bit/promote").status_code == 409
    fixed = detail["definition"].replace(", bash, passwd", "").replace("platforms:", "run-user: _daemon_\nplatforms:")
    after = client.post("/api/images/fluent-bit/build", json={"definition": fixed}).json()
    assert all(s["ok"] for s in after["stages"])
    assert client.post("/api/images/fluent-bit/promote").json()["state"] == "up to date"


def test_privileged_port_fails():
    text = DEFINITIONS["nginx"].replace("port: 8080", "port: 80")
    after = client.post("/api/images/nginx/build", json={"definition": text}).json()
    assert [c["id"] for c in after["checks"] if not c["ok"]] == ["unprivileged-port"]
    assert after["candidate"] is None


@pytest.mark.parametrize("text", ["{", "- a", DEFINITIONS["nginx"].replace("nginx_bins", "nope_bins"),
                                  DEFINITIONS["redis"], DEFINITIONS["nginx"] + "#" * 5000])
def test_bad_definitions_are_rejected(text):
    assert client.post("/api/images/nginx/build", json={"definition": text}).status_code == 422
    with pytest.raises(DefinitionError):
        parse(text, expected_name="nginx")


def test_cli_writes_an_oci_layout(tmp_path):
    good, bad = tmp_path / "good.yaml", tmp_path / "bad.yaml"
    good.write_text(DEFINITIONS["nginx"])
    bad.write_text(DEFINITIONS["fluent-bit"])
    assert main([str(good), str(tmp_path / "out")]) == 0
    assert (tmp_path / "out" / "index.json").exists()
    assert main([str(bad), str(tmp_path / "blocked")]) == 1
    assert not (tmp_path / "blocked").exists()


def test_page_and_health():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Minimal image release gate" in client.get("/").text
