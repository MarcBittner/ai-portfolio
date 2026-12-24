import io
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from repairdesk import note, table
from repairdesk.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def post(path, **body):
    return client.post(f"/api/{path}", json=body)


def test_board_puts_the_loudest_alarm_first():
    rows = post("board").json()["sites"]
    assert len(rows) == 6 and rows[0]["monitor"]["drift"] == max(r["monitor"]["drift"] for r in rows)


def test_a_closed_gate_needs_a_reason():
    r = post("ship", site="kettle", repair="tune")
    assert r.status_code == 409 and "write a reason" in r.json()["detail"]
    r = post("ship", site="kettle", repair="tune", reason="The customer wants it today").json()
    assert r["override"] and r["outcome"] == "rolled_back"
    assert not post("ship", site="kettle", repair="feed", reason="ignored").json()["override"]


def test_own_conditions_change_the_advice():
    own = {"gain": 1, "offset": 0, "noise": 0, "mix": [34, 30, 8, 28], "refit": 0, "fades": True}
    assert post("repairs", site="own", own=own).json()["decision"]["repair"] == "leave"
    dim = post("repairs", site="own", own={**own, "gain": 0.55}).json()
    assert next(r for r in dim["repairs"] if r["repair"] == "leave")["status"] != "pass"
    assert post("ship", site="own", own={**own, "gain": 0.55}, repair="feed", reason="trying it").status_code == 200


@pytest.mark.parametrize("path,body", [
    ("repairs", {"site": "kettle", "rounds": 5}), ("repairs", {"site": "kettle", "floor": 0.2}),
    ("repairs", {"site": "own", "own": {"mix": [0, 0, 0, 0]}}), ("repairs", {"site": "own", "own": {"gain": 9}}),
    ("ship", {"site": "kettle", "repair": "magic"}),
])
def test_bad_input_is_refused(path, body):
    assert post(path, **body).status_code == 422


def test_unknown_feed_and_oversize():
    assert post("repairs", site="nowhere").status_code == 404
    assert client.post("/api/tables", content=b"x" * 3_100_000).status_code == 413


def test_one_class_only_feed_does_not_break():
    r = post("repairs", site="own", own={"mix": [0, 0, 100, 0]})
    assert r.status_code == 200
    assert next(x for x in r.json()["repairs"] if x["repair"] == "tune")["status"] == "impossible"
    assert post("ship", site="own", own={"mix": [0, 0, 100, 0]}, repair="tune", reason="try it").status_code == 409


def test_two_visitors_get_their_own_answers():
    asks = [{"site": "kettle"}, {"site": "sable", "rounds": 2}, {"site": "kettle", "floor": 0.95}] * 3
    with ThreadPoolExecutor(6) as pool:
        got = [r.json()["decision"]["repair"] for r in pool.map(lambda b: post("repairs", **b), asks)]
    assert got[:2] == ["feed", "mix"] and got[:3] == got[3:6] == got[6:] and got[2] != "feed"


# The reader's own tables

def test_sample_tables_find_the_unit_change():
    r = post("tables", **client.get("/api/sample-tables").json()).json()
    assert r["decision"]["repair"] == "feed" and r["drift"][0]["column"] == "temperature"
    assert r["labels"] == {"proof": 90, "teach": 30}
    assert next(x for x in r["repairs"] if x["repair"] == "leave")["status"] == "fail"


def test_columns_may_come_in_another_order():
    s = table.sample()
    head, *rows = [line.split(",") for line in s["field_csv"].splitlines()]
    turned = "\n".join(",".join(r[i] for i in (3, 1, 0, 2)) for r in [head, *rows])
    a, b = table.run(**s, floor=0.8, home_tol=0.02), table.run(s["home_csv"], turned, 0.8, 0.02)
    assert a == b


def test_field_rows_without_labels_ask_for_labels():
    s = table.sample()
    bare = "\n".join(line.rsplit(",", 1)[0] + "," if i else line for i, line in enumerate(s["field_csv"].splitlines()))
    d = table.run(s["home_csv"], bare, 0.8, 0.02)
    assert d["decision"]["action"] == "label" and d["labels"]["proof"] == 0


@pytest.mark.parametrize("change,message", [
    (lambda t: t.replace("label", "class", 1), "no column named label"),
    (lambda t: t.replace("temperature", "heat", 1), "same columns"),
    (lambda t: t.replace("\n", "\nabc,1,2,normal\n", 1), "line 2: temperature is not a usable number"),
    (lambda t: t.replace("\n", "\nnan,1,2,normal\n", 1), "not a usable number"),
    (lambda t: t.replace("\n", "\n1,2,normal\n", 1), "3 cells"),
    (lambda t: "", "header line"),
    (lambda t: t.split("\n")[0] + "\n,,,\n,,,", "every row is empty"),
])
def test_damaged_tables_name_the_line(change, message):
    s = table.sample()
    r = post("tables", home_csv=s["home_csv"], field_csv=change(s["field_csv"]))
    assert r.status_code == 422 and message in r.json()["detail"]


def test_a_huge_cell_is_refused_not_crashed():
    s = table.sample()
    r = post("tables", home_csv=s["home_csv"], field_csv=s["field_csv"] + '\n"' + "9" * 200_000 + '",1,1,normal')
    assert r.status_code == 422


# The note

def kettle_facts():
    from repairdesk import sites
    return note.facts("Kettle Narrows", 0.8, sites.bake_off(sites.SITES["kettle"], 1, 0.8, 0.02))


def test_the_model_text_is_checked():
    f = kettle_facts()
    right = f["chosen"]["right"]
    good = f"The camera sent flat pictures. After the change, {right} of 120 checked pictures were right."
    assert note.write(f, chat=lambda *_: (good, "test model"))["source"] == "test model"
    for bad, why in [(good + " That is 99.9% certain.", "number"), (good + " You should retrain soon.", "action"),
                     (good + " About ninety of them were ships.", "number"), (good + " Half were wrong before.", "number"),
                     (good + " Please replace the camera.", "action"),
                     ("", "empty")]:
        out = note.write(f, chat=lambda *_, bad=bad: (bad, "test model"))
        assert out["source"] == "template" and why in out["reason"]
        assert out["decision"] == "Decision for Kettle Narrows: correct the feed."


def test_every_template_passes_the_same_check():
    from repairdesk import sites
    for key, rounds in [("marrow", 1), ("kettle", 1), ("sable", 1), ("sable", 2), ("dunn", 3), ("fallow", 1)]:
        f = note.facts("x", 0.8, sites.bake_off(sites.SITES[key], rounds, 0.8, 0.02))
        assert note.problem(note.template(f), f) == ""


class Gateway(BaseHTTPRequestHandler):
    reply = b""

    def do_POST(self):
        self.rfile.read(int(self.headers["content-length"]))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(self.reply)

    def log_message(self, *_):
        pass


def test_gateway_answers_breaks_and_disappears(monkeypatch):
    server = HTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    text = "The camera now sends flatter pictures, and the change brings them back to what the model knows."
    Gateway.reply = json.dumps({"choices": [{"message": {"content": text}}], "x_label": "small model"}).encode()
    out = post("note", site="kettle").json()
    assert (out["text"], out["source"]) == (text, "small model")
    for broken in (b"not json", b"[]", b'{"choices": []}', b'{"choices": [{"message": {"content": null}}]}'):
        Gateway.reply = broken
        assert post("note", site="kettle").json()["source"] == "template"
    server.shutdown()
    server.server_close()
    out = post("note", site="kettle")
    assert out.status_code == 200 and "did not answer" in out.json()["reason"]


def test_the_page_knows_every_feed():
    from repairdesk import sites
    script = client.get("/static/app.js").text
    assert f"const FEEDS = {list(sites.SITES)}" in script


def test_page_and_health():
    assert client.get("/health").json() == {"status": "ok"}
    assert io.StringIO(client.get("/").text).readline().strip().lower() == "<!doctype html>"
