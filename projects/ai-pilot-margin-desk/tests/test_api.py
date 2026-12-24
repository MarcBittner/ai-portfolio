import copy
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from margindesk.main import app

client = TestClient(app)


@pytest.fixture
def sample():
    return client.get("/api/sample").json()


def ask(s, **limits):
    body = {k: copy.deepcopy(s[k]) for k in ("economics", "limits", "pilots")}
    body["limits"].update(limits)
    return body


def decisions(body):
    r = client.post("/api/review", json=body)
    assert r.status_code == 200, r.text
    return {p["id"]: p["decision"] for p in r.json()["pilots"]}


def win_back(s, with_reply):
    text = s["note"]["note"] + ("\n" + s["note"]["reply"] if with_reply else "")
    r = client.post("/api/read-note", json={"text": text}).json()
    f = {k: v["value"] for k, v in r["fields"].items()}

    def arm(a):
        return {"units": f[f"{a}_units"], "successes": f[f"{a}_successes"], "giveaways": f.get(f"{a}_giveaways", 0)}
    return {**s["note"]["about"], "id": "win-back-writer", "comparison": f.get("comparison", "none"), "ai": arm("ai"),
            "control": arm("control") if with_reply else None, "value_kind": "orders",
            **{k: f[k] for k in ("claim", "annual_units", "orders_per_success", "run_cost", "setup_cost", "build_weeks")}}


def test_health():
    assert client.get("/health").status_code == 200


def test_the_guided_path(sample):
    before = decisions(ask(sample))
    assert [i for i, d in before.items() if d == "scale"] == ["product-finder-quiz", "cancel-save-agent", "invoice-coding"]
    body = ask(sample)
    body["pilots"].append(win_back(sample, with_reply=False))
    assert decisions(body)["win-back-writer"] == "test"
    row = next(p for p in client.post("/api/review", json=body).json()["pilots"] if p["id"] == "win-back-writer")
    assert row["why"].startswith("No group without the tool is reported")  # the note is silent; it does not say nobody was
    body["pilots"][-1] = win_back(sample, with_reply=True)
    after = decisions(body)
    assert after["win-back-writer"] == "scale"
    assert after["cancel-save-agent"] == "queue"


def test_ten_thousand_dollars_more_changes_the_plan(sample):
    got = decisions(ask(sample, cash=70_000))
    assert (got["stock-forecast"], got["cancel-save-agent"]) == ("scale", "queue")


def test_every_pilot_gets_a_reason_and_a_next_step(sample):
    r = client.post("/api/review", json=ask(sample)).json()
    assert all(p["why"] and p["next_step"] for p in r["pilots"])
    care = next(p for p in r["pilots"] if p["id"] == "care-answer-agent")
    assert "11 of 600" in care["why"] and "268" in care["next_step"]
    for p in sample["pilots"]:
        assert p["name"] in r["memo"]


def test_wrong_input_is_answered_in_words(sample):
    body = ask(sample)
    body["pilots"][0]["ai"]["successes"] = 99_999
    r = client.post("/api/review", json=body)
    assert r.status_code == 422
    assert r.json()["error"] == "Cancel-save agent, group with the tool: more successes than people in the group."
    body = ask(sample)
    body["economics"]["shipping_cost"] = 500
    assert "order earns nothing" in client.post("/api/review", json=body).json()["error"]
    assert client.post("/api/review", content=b"{", headers={"content-type": "application/json"}).status_code == 422
    body = ask(sample, build_weeks=-1)
    assert client.post("/api/review", json=body).json()["error"].startswith("Build weeks:")
    assert client.post("/api/review", json=ask(sample, cash=1e12)).json()["error"] \
        == "One-off cash: must be at most 100,000,000,000."


def test_an_empty_review_is_allowed(sample):
    body = ask(sample) | {"pilots": []}
    assert client.post("/api/review", json=body).json()["plan_total"] == 0


def test_csv_round_trip(sample):
    text = client.post("/api/to-csv", json={"pilots": sample["pilots"]}).json()["csv"]
    back = client.post("/api/from-csv", json={"csv": text})
    assert back.status_code == 200, back.text
    body = ask(sample)
    assert decisions(body | {"pilots": back.json()["pilots"]}) == decisions(body)


def test_csv_writes_whole_dollars_without_a_decimal_point(sample):
    text = client.post("/api/to-csv", json={"pilots": sample["pilots"]}).json()["csv"]
    assert ",3244000," in text and ".0," not in text


def test_csv_cells_cannot_start_a_formula(sample):
    sample["pilots"][0]["name"] = "=HYPERLINK(1)"
    text = client.post("/api/to-csv", json={"pilots": sample["pilots"]}).json()["csv"]
    assert "\n=HYPER" not in text and ",=HYPER" not in text


@pytest.mark.parametrize("csv, words", [
    ("", "empty"), ("a,b\n1,2", "missing"),
    ("name,team,comparison,ai_units,ai_successes,annual_units,value_kind\nX,Y,none,ten,1,100,orders", "Row 2"),
    ("name,team,comparison,ai_units,ai_successes,annual_units,value_kind\nX,Y,maybe,10,1,100,orders", "Row 2"),
])
def test_bad_csv_names_the_place(csv, words):
    r = client.post("/api/from-csv", json={"csv": csv})
    assert r.status_code == 422 and words in r.json()["error"]


def test_note_limits():
    assert client.post("/api/read-note", json={"text": "  "}).status_code == 422
    assert client.post("/api/read-note", json={"text": "x" * 6001}).status_code == 422
    assert client.post("/api/read-note", content=b"x" * 400_000).status_code == 413


def test_dead_model_address_still_answers(sample, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/read-note", json={"text": sample["note"]["note"]})
    assert r.status_code == 200 and r.json()["source"] == "rules" and r.json()["model_problem"]


def test_a_live_model_is_asked_and_checked(sample, monkeypatch):
    seen = {}

    class Fake(BaseHTTPRequestHandler):
        def do_POST(self):
            seen["path"] = self.path
            seen["body"] = json.loads(self.rfile.read(int(self.headers["content-length"])))
            answer = {"ai_units": {"value": 8200, "quote": "615 of 8,200 customers"},
                      "control_units": {"value": 8000, "quote": "a group of 8,000 was held back"}}
            text = json.dumps({"choices": [{"message": {"content": "Here: " + json.dumps(answer)}}]}).encode()
            self.send_response(200)
            self.send_header("content-length", str(len(text)))
            self.end_headers()
            self.wfile.write(text)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    r = client.post("/api/read-note", json={"text": sample["note"]["note"]}).json()
    server.shutdown()
    assert seen["path"] == "/v1/chat/completions" and seen["body"]["model"]
    assert r["source"] == "model" and r["fields"]["ai_units"]["by"] == "model"
    assert r["refused"][0]["field"] == "control_units" and "control_units" not in r["fields"]


def test_a_model_that_drips_its_answer_is_cut_off(sample, monkeypatch):
    class Drip(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["content-length"]))
            self.send_response(200)
            self.send_header("content-length", "500")
            self.end_headers()
            try:
                for _ in range(30):
                    self.wfile.write(b" ")
                    time.sleep(0.1)
            except OSError:
                pass

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Drip)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("LLM_TIMEOUT", "0.5")
    start = time.monotonic()
    r = client.post("/api/read-note", json={"text": sample["note"]["note"]}).json()
    assert time.monotonic() - start < 2
    assert r["source"] == "rules" and r["model_problem"] == "did not answer in time"
    server.shutdown()


def test_the_largest_review_answers_quickly(sample):
    one = sample["pilots"][1]
    body = ask(sample, build_weeks=60, cash=200_000)
    body["pilots"] = [{**one, "id": f"p{i}", "name": f"P{i}", "team": f"T{i}", "annual_units": 900_000 + i * 1000}
                      for i in range(14)]
    start = time.monotonic()
    assert client.post("/api/review", json=body).status_code == 200
    assert time.monotonic() - start < 3


def test_unknown_addresses():
    assert client.get("/api/nope").status_code == 404
