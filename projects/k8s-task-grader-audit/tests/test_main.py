import gzip

import pytest
from fastapi.testclient import TestClient

from graderaudit import main

client = TestClient(main.app)


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Kubernetes" in client.get("/").text


def test_checker_is_sent_packed_and_says_so(tmp_path, monkeypatch):
    (tmp_path / "checker.wasm.gz").write_bytes(gzip.compress(b"\0asm"))
    monkeypatch.setattr(main, "WEB", tmp_path)
    r = client.get("/checker.wasm")
    assert r.content == b"\0asm" and r.headers["content-type"] == "application/wasm"
    assert r.headers["cache-control"] == "no-cache"


@pytest.mark.parametrize("path", ["/checker.wasm", "/nothing"])
def test_missing_files_are_404(path, tmp_path, monkeypatch):
    monkeypatch.setattr(main, "WEB", tmp_path)
    assert client.get(path).status_code == 404


def test_cluster_check_has_no_difference():
    check = client.get("/cluster-check.json").json()
    assert check["differences"] == [] and check["verdicts"] > 200
