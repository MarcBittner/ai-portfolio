import importlib

import pytest
from fastapi.testclient import TestClient

from setdesk import main

from .test_message import ONE


@pytest.fixture
def site(tmp_path, monkeypatch):
    for name, text in {"index.html": "<p>desk</p>", "assets/a.js": "let a", "assets/a.js.gz": "packed", "wasm/x.wasm": "w"}.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text)
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    (tmp_path.parent / "secret.txt").write_text("secret")
    yield TestClient(importlib.reload(main).app)


def test_health_and_page(site):
    assert site.get("/health").json() == {"ok": True, "page": True}
    r = site.get("/")
    assert r.text == "<p>desk</p>" and "connect-src 'self'" in r.headers["content-security-policy"]


def test_large_files_go_out_packed_only_to_those_who_can_read_it(site):
    r = site.get("/assets/a.js", headers={"accept-encoding": "identity"})
    assert r.text == "let a" and "content-encoding" not in r.headers
    with site.stream("GET", "/assets/a.js", headers={"accept-encoding": "gzip"}) as r:
        assert r.headers["content-encoding"] == "gzip" and r.headers["content-type"].startswith("text/javascript")


@pytest.mark.parametrize("path", ["/nothing", "/../secret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt", "/assets/a.js.gz", "/docs"])
def test_unknown_addresses_lead_home(site, path):
    r = site.get(path)
    assert r.status_code == 404 and "secret" not in r.text and 'href="/"' in r.text


def test_message_without_a_model(site):
    r = site.post("/api/message", json=ONE)
    assert r.json()["note"] == "Fixed text. No model is connected."
    assert r.headers["cache-control"] == "private, no-store"


def test_without_a_model_no_call_is_counted(site):
    for _ in range(3):
        site.post("/api/message", json=ONE)
    assert main._calls == []


def test_message_with_a_dead_gateway(site, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = site.post("/api/message", json=ONE)
    assert r.status_code == 200 and "did not answer" in r.json()["note"]


@pytest.mark.parametrize("change", [{"photo": "data:image/jpeg;base64,AAAA"}, {"lang": "xx"}, {"asks": []}, {"photos": -1},
                                    {"asks": [{"kind": "original"}]}, {"asks": [{"kind": "turn"}]}, {"state": "close"}])
def test_anything_but_the_facts_is_refused(site, change):
    assert site.post("/api/message", json={**ONE, **change}).status_code == 422


def test_a_picture_is_too_large_for_the_only_route_that_takes_a_body(site):
    assert site.post("/api/message", content=b"x" * 30_000).status_code == 413
    assert {r.path for r in site.app.routes if "POST" in (r.methods or ())} == {"/api/message"}
