import asyncio
import importlib
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from changedesk import model
from changedesk.model import Limits, php_file, repair

GOOD = "<?php\nfinal class OrderHistory\n{\n}\n"


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "engine").mkdir()
    (tmp_path / "index.html").write_text("<h1>desk</h1>")
    (tmp_path / "engine" / "php-1.wasm").write_bytes(b"plain")
    (tmp_path / "engine" / "php-1.wasm.br").write_bytes(b"packed")
    (tmp_path.parent / "secret.txt").write_text("secret")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    from changedesk import main

    return TestClient(importlib.reload(main).app)


def ask(chat, code=GOOD, limits=None):
    return asyncio.run(repair(code, "order 1 is missing", "visitor", limits or Limits(10, 10), chat))


def answers(text):
    async def chat(code, comment):
        return text, "some model"
    return chat


def test_health_and_page(client):
    assert client.get("/health").json() == {"status": "ok", "page": True}
    assert "desk" in client.get("/").text


def test_wasm_goes_out_packed_only_to_those_who_can_read_it(client):
    plain = client.get("/engine/php-1.wasm", headers={"accept-encoding": "identity"})
    assert plain.content == b"plain" and "content-encoding" not in plain.headers
    with client.stream("GET", "/engine/php-1.wasm", headers={"accept-encoding": "gzip, br"}) as packed:
        assert packed.headers["content-encoding"] == "br"
        assert packed.headers["content-type"] == "application/wasm"
        assert b"".join(packed.iter_raw()) == b"packed"


@pytest.mark.parametrize("path", ["/nothing", "/..%2fsecret.txt", "/%2e%2e/secret.txt", "/engine/php-1.wasm.br"])
def test_nothing_else_is_served(client, path):
    assert client.get(path).status_code == 404


def test_a_wrong_address_shows_a_page_with_a_way_back(client, tmp_path):
    (tmp_path / "404.html").write_text("<a href='/'>Open the desk</a>")
    answer = client.get("/nothing", headers={"accept": "text/html,*/*"})
    assert answer.status_code == 404 and "Open the desk" in answer.text
    assert answer.headers["cache-control"] == "no-cache"


def test_the_model_is_named_only_when_one_is_set(monkeypatch):
    sent = []

    def handle(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"model": "m", "choices": [{"message": {"content": "text"}}]})

    real = httpx.AsyncClient
    monkeypatch.setattr(model.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handle), **kw))
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway/v1/")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    assert asyncio.run(model.ask("code", "comment")) == ("text", "m")
    monkeypatch.setenv("LLM_MODEL", "some-model")
    asyncio.run(model.ask("code", "comment"))
    assert "model" not in sent[0] and sent[1]["model"] == "some-model"


def test_without_a_model_the_answer_says_so(client):
    answer = client.post("/api/repair", json={"code": GOOD, "comment": "x"})
    assert answer.status_code == 200
    assert answer.json() == {"source": "none", "reason": "No model is connected to this page."}


def test_an_oversized_change_is_refused(client):
    assert client.post("/api/repair", json={"code": "x" * 20_001, "comment": "x"}).status_code == 422


def test_a_complete_file_is_passed_on_with_the_name_of_the_model():
    fixed = GOOD.replace("{\n", "{\n    // fixed\n")
    assert ask(answers(f"Here:\n```php\n{fixed}```\nDone.")) == {"source": "model", "label": "some model", "code": fixed}


@pytest.mark.parametrize("text", ["Sorry.", "```php\n$where .= ' AND ';\n```", "```php\n<?php\nclass Other {}\n```",
                                  "```php\n<?php class OrderHistory {}" + " " * 9 + "x" * 20_000 + "\n```"])
def test_an_unusable_answer_is_not_used(text):
    assert php_file(text) is None
    assert ask(answers(text))["source"] == "none"


def test_the_same_file_back_is_not_an_answer():
    assert ask(answers(f"```php\n{GOOD}```"))["reason"] == "The model sent the same file back."


@pytest.mark.parametrize("error", [httpx.ReadTimeout("slow"), httpx.InvalidURL("bad port"), KeyError("choices"), ValueError("not json")])
def test_a_failing_model_gives_the_plain_answer(error):
    async def chat(code, comment):
        raise error
    assert ask(chat) == {"source": "none", "reason": "The model did not answer."}


def test_limits_count_by_visitor_and_by_day_and_open_again():
    now = [0.0]
    limits = Limits(per_visitor_hour=2, per_day=3, clock=lambda: now[0])
    assert [limits.allow("a") for _ in range(3)] == [True, True, False]
    assert [limits.allow("b"), limits.allow("c")] == [True, False]
    now[0] = 3601
    assert limits.allow("a") is False
    now[0] = 86401
    assert limits.allow("a") is True
