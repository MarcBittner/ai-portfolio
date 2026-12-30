import gzip

from fastapi.testclient import TestClient

from coachmem.main import app, web_files


def test_health():
    assert TestClient(app).get("/health").json() == {"ok": True}


def test_compressed_copies_are_served(tmp_path):
    body = b"\0asm" * 40000
    (tmp_path / "db.wasm").write_bytes(body)
    (tmp_path / "db.wasm.gz").write_bytes(gzip.compress(body, 9))
    (tmp_path / "db.wasm.br").write_bytes(b"brotli stand-in")
    (tmp_path / "db.data").write_bytes(body)
    (tmp_path / "db.data.gz").write_bytes(gzip.compress(body, 9))
    client = TestClient(web_files(tmp_path))

    zipped = client.get("/db.wasm", headers={"Accept-Encoding": "gzip"})
    assert zipped.headers["content-encoding"] == "gzip"
    assert zipped.headers["content-type"] == "application/wasm"
    assert zipped.headers["vary"] == "Accept-Encoding"
    assert zipped.content == body
    assert int(zipped.headers["content-length"]) < len(body)

    with client.stream("GET", "/db.wasm", headers={"Accept-Encoding": "gzip, br"}) as br:
        assert br.headers["content-encoding"] == "br"
        assert b"".join(br.iter_raw()) == b"brotli stand-in"

    data = client.get("/db.data", headers={"Accept-Encoding": "gzip, br"})
    assert data.headers["content-encoding"] == "gzip"
    assert data.headers["content-type"] == "application/octet-stream"

    plain = client.get("/db.wasm", headers={"Accept-Encoding": "br;q=0, identity"})
    assert "content-encoding" not in plain.headers
    assert plain.headers["vary"] == "Accept-Encoding"
    assert plain.content == body

    again = client.get("/db.wasm", headers={"Accept-Encoding": "gzip", "If-None-Match": zipped.headers["etag"]})
    assert again.status_code == 304
