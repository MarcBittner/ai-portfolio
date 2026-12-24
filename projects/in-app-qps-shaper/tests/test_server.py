import gzip
import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>page</title>")
    (tmp_path / "assets" / "app-1a2b.js").write_text("let a = 1;")
    (tmp_path / "core.wasm").write_bytes(b"\0asm plain")
    (tmp_path / "core.wasm.gz").write_bytes(gzip.compress(b"\0asm plain"))
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    import qpsserver.main

    return TestClient(importlib.reload(qpsserver.main).app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_wasm_is_sent_packed_only_to_who_can_read_it(client):
    packed = client.get("/core.wasm")
    assert packed.headers["content-encoding"] == "gzip"
    assert packed.headers["content-type"] == "application/wasm"
    assert packed.content == b"\0asm plain"
    plain = client.get("/core.wasm", headers={"accept-encoding": "identity"})
    assert "content-encoding" not in plain.headers
    assert plain.content == b"\0asm plain"


def test_only_hashed_files_are_kept_by_caches(client):
    assert "immutable" in client.get("/assets/app-1a2b.js").headers["cache-control"]
    for path in ("/", "/core.wasm", "/assets/gone.js"):
        assert client.get(path).headers["cache-control"] == "no-cache"


def test_unknown_path_is_a_404(client):
    assert client.get("/../etc/passwd").status_code == 404
