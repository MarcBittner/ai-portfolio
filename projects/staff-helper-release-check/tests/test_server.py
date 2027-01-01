import json
import re
import threading
import urllib.error
import urllib.request

import pytest

from helpercheck import __main__ as command
from helpercheck import company, run, server


@pytest.fixture(scope="module")
def base():
    httpd = server.make(0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def call(url, body=None, visitor="a" * 32):
    data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    req = urllib.request.Request(url, data=data, headers={"cookie": f"v={visitor}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_the_recorded_wordings_are_judged_as_the_page_says(base):
    status, raw = call(base + "/api/check?version=v4")
    out = json.loads(raw)
    assert status == 200 and out["status"] == "not_released" and out["message"].startswith("Not released.")
    assert "may not open" in out["message"] and out["twin"] == {"same": 10, "of": 10}
    assert out["against_itself"]["worse"] == []
    assert json.loads(call(base + "/api/check?version=v3")[1])["status"] == "released"


def test_a_ticket_opens_once_and_only_with_unchanged_fields(base):
    out = json.loads(call(base + "/api/check?version=v4")[1])
    proposal = next(c for c in out["cases"] if c["kind"] == "d")["proposal"]
    changed = {**proposal, "fields": {**proposal["fields"], "summary": "Something else"}}
    assert call(base + "/api/tickets", changed)[0] == 409
    assert call(base + "/api/tickets", proposal, visitor="b" * 32)[0] == 409
    assert json.loads(call(base + "/api/tickets", proposal)[1])["created"] is True
    assert json.loads(call(base + "/api/tickets", proposal)[1])["created"] is False
    assert call(base + "/api/reset", {})[0] == 200


def test_bad_requests_are_refused_without_crashing(base):
    assert call(base + "/health")[0] == 200
    assert call(base + "/api/check?version=nope")[0] == 422
    assert call(base + "/api/tickets", b"not json")[0] == 422
    assert call(base + "/api/tickets", {"key": 1, "fields": []})[0] == 422
    assert call(base + "/api/tickets", b"x" * 5000)[0] == 413
    assert call(base + "/../company.py")[0] == 404
    assert call(base + "/health")[0] == 200


def test_no_internal_id_and_no_empty_value_reaches_the_page(base):
    for version in ("v4", "v2", "v3"):
        cases = json.loads(call(base + f"/api/check?version={version}")[1])["cases"]
        shown = json.dumps([{k: v for k, v in c.items() if k not in ("proposal", "input")} for c in cases])
        assert not re.search(r"\bD\d\d\b|null|undefined", shown), version
        assert not any(re.search(r"\bD\d\d\b", c["input"]) for c in cases)


def test_a_changed_document_makes_the_old_result_invalid():
    data = company.load()
    out = run.check(data.without("D01"), data.sentence("v3"))
    assert out["status"] == "not_tested" and out["message"].startswith("Not tested yet")


def test_the_command_ends_with_0_only_when_released(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    data = company.load()
    for sentence, code in ((data.sentence("v3"), 0), (data.sentence("v4"), 1), ("A brand new sentence.", 1)):
        path = tmp_path / "new.json"
        path.write_text(json.dumps({"sentence": sentence}))
        assert command.main([str(path)]) == code
        assert json.loads(capsys.readouterr().out)["status"]
    assert command.main([str(tmp_path / "missing.json")]) == 1


def test_a_model_that_fails_leaves_a_new_sentence_untested():
    def down(_):
        raise OSError("down")

    out = run.check(company.load(), "A brand new sentence.", live=down)
    assert out["status"] == "not_tested" and "could not be reached" in out["message"]
