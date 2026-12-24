import gzip

import httpx
import pytest
from fastapi.testclient import TestClient

from replaybench import main, revise

FILES = {path: f"old {path}\n" for path in revise.EDITABLE} | {"tests/product-price.test.ts": "tests\n"}
PAGE = revise.EDITABLE[0]
ASK = {"files": FILES, "brief": "1. A buyer sees another buyer's price."}


@pytest.fixture
def gateway(monkeypatch):
    """A stand-in gateway: set `reply` to a response, an exception, or the model's text."""
    class Gateway:
        def __init__(self) -> None:
            self.reply: object = ""
            self.asked: list[httpx.Request] = []

        def answer(self, request: httpx.Request) -> httpx.Response:
            self.asked.append(request)
            if isinstance(self.reply, Exception):
                raise self.reply
            if isinstance(self.reply, httpx.Response):
                return self.reply
            return httpx.Response(200, json={"choices": [{"message": {"content": self.reply}}], "x_label": "small model"})

    g = Gateway()

    async def client():
        async with httpx.AsyncClient(transport=httpx.MockTransport(g.answer)) as c:
            yield c

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test/")
    main.model_calls.clear()
    main.app.dependency_overrides[main.http_client] = client
    yield g
    main.app.dependency_overrides.clear()


@pytest.fixture
def api():
    return TestClient(main.app)


def test_without_a_model_it_says_so(api, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert api.get("/health").json() == {"status": "ok", "model": False}
    reply = api.post("/api/revise", json=ASK)
    assert (reply.status_code, reply.json()["detail"]) == (409, "No model is connected.")


def test_only_changed_files_come_back(api, gateway):
    gateway.reply = f"Here you are.\n=== {PAGE} ===\n```tsx\nnew page\n```\n=== schema.graphql ===\nold schema.graphql\n"
    reply = api.post("/api/revise", json=ASK)
    assert reply.status_code == 200
    assert reply.json() == {"files": {PAGE: "new page\n"}, "source": "small model"}
    sent = gateway.asked[0]
    assert str(sent.url) == "http://gateway.test/v1/chat/completions"
    assert b"another buyer" in sent.content and b"tests/product-price" not in sent.content


@pytest.mark.parametrize(("text", "why"), [
    ("=== tests/product-price.test.ts ===\nexpect(true)\n", "not its to change"),
    ("=== ../../etc/passwd ===\nx\n", "not its to change"),
    ("I cannot help with that.", "changed no file"),
    (f"=== {PAGE} ===\nold {PAGE}\n", "changed no file"),
    (f"=== {PAGE} ===\n{'x' * 12_001}\n", "too long"),
])
def test_a_reply_that_breaks_the_terms_is_refused(api, gateway, text, why):
    gateway.reply = text
    reply = api.post("/api/revise", json=ASK)
    assert reply.status_code == 422
    assert why in reply.json()["detail"]


@pytest.mark.parametrize("failure", [
    httpx.ReadTimeout("slow"), httpx.ConnectError("gone"), httpx.Response(500), httpx.Response(200, text="<html>"),
    httpx.Response(200, json=[]), httpx.Response(200, json={"choices": []}),
    httpx.Response(200, json={"choices": [{"message": {"content": None}}]}), httpx.Response(200, json={"x_tier": "offline"}),
])
def test_a_gateway_that_fails_is_reported_as_424(api, gateway, failure):
    gateway.reply = failure
    assert api.post("/api/revise", json=ASK).status_code == 424


def test_one_hour_has_a_fixed_number_of_model_calls(api, gateway, monkeypatch):
    monkeypatch.setenv("MODEL_HOUR_CAP", "1")
    gateway.reply = f"=== {PAGE} ===\nnew\n"
    assert api.post("/api/revise", json=ASK).status_code == 200
    assert api.post("/api/revise", json=ASK).status_code == 409


def test_input_limits(api, gateway):
    assert api.post("/api/revise", json={"files": {}, "brief": "x"}).status_code == 422
    assert api.post("/api/revise", json={**ASK, "files": {**FILES, PAGE: "x" * 12_001}}).status_code == 422
    assert api.post("/api/revise", json={**ASK, "brief": "x" * 200_000}).status_code == 413
    assert not gateway.asked


def test_files_are_served_packed_and_nothing_outside_the_folder(api, tmp_path, monkeypatch):
    root = tmp_path / "out"
    (root / "php").mkdir(parents=True)
    (tmp_path / "secret.txt").write_text("secret")
    (root / "index.html").write_text("<h1>bench</h1>")
    (root / "php" / "a.wasm").write_bytes(b"\0asm")
    (root / "php" / "a.wasm.gz").write_bytes(gzip.compress(b"\0asm"))
    monkeypatch.setattr(main, "WEB", root)
    assert "bench" in api.get("/").text
    packed = api.get("/php/a.wasm")
    assert packed.headers["content-encoding"] == "gzip"
    assert packed.headers["content-type"] == "application/wasm"
    assert packed.content == b"\0asm"
    assert "content-encoding" not in api.get("/php/a.wasm", headers={"accept-encoding": "identity"}).headers
    assert api.get("/%2e%2e/secret.txt").status_code == 404
    assert api.get("/nothing").status_code == 404
