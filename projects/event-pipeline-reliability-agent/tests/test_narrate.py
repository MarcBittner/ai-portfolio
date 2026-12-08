import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from pipewatch import agent, narrate


def make_gateway(reply, tier="fallback"):
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length", 0)))
            body = json.dumps({"model": "qwen", "x_tier": tier, "x_label": "small CPU model",
                               "choices": [{"message": {"content": reply}}]}).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


@pytest.fixture
def inv():
    return agent.investigate("schema-regression", 0)


def use(monkeypatch, srv):
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")


def test_no_gateway_gives_labelled_deterministic_text(inv):
    n = narrate.narrate(inv)
    assert n["source"] == "deterministic"
    assert "[c1]" in n["text"]


def test_valid_model_draft_is_kept_and_labelled(inv, monkeypatch):
    ratio = inv["cells"][0]["ratio"]
    use(monkeypatch, make_gateway(f"Drops are {ratio} times baseline [c1] and trace to "
                                  "producer sdk-3.8.1 [c4]."))
    n = narrate.narrate(inv)
    assert n["source"] == "model"
    assert "small CPU model" in n["label"]


def test_draft_citing_missing_cell_is_rejected(inv, monkeypatch):
    use(monkeypatch, make_gateway("The cause is the deploy [c99]."))
    n = narrate.narrate(inv)
    assert n["source"] == "rejected" and "do not exist" in n["label"]
    assert n["text"] == n["deterministic"]


def test_draft_with_invented_number_is_rejected(inv, monkeypatch):
    use(monkeypatch, make_gateway("Drops rose 87 percent [c1]."))
    assert narrate.narrate(inv)["source"] == "rejected"


def test_draft_without_citation_is_rejected(inv, monkeypatch):
    use(monkeypatch, make_gateway("Probably the deploy."))
    assert "cited no evidence" in narrate.narrate(inv)["label"]


def test_offline_tier_is_not_presented_as_a_model(inv, monkeypatch):
    use(monkeypatch, make_gateway("canned", tier="offline"))
    assert narrate.narrate(inv)["source"] == "deterministic"


def test_ask_validates_model_query_and_falls_back(monkeypatch):
    use(monkeypatch, make_gateway('{"calc":"drop_rate","group_by":["secret_col"]}'))
    r = narrate.ask("drops by project", "collector")
    assert r["source"] == "keywords"
    use(monkeypatch, make_gateway('{"calc":"drop_rate","group_by":["region"],'
                                  '"where":[{"col":"stage","op":"=","val":"collector"}]}'))
    r = narrate.ask("drops by region", "collector")
    assert r["source"] == "model" and r["spec"]["group_by"] == ["region"]
