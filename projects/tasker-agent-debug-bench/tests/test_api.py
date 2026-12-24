"""The bench over HTTP, the live model and the ways it goes wrong."""
import copy
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from taskerbench import llm, reader
from taskerbench.main import app
from taskerbench.sample import SAMPLE

BASE, CASES = SAMPLE["build"], SAMPLE["cases"]
api = TestClient(app)


def body(draft=None, **extra):
    settings = {**BASE["settings"], **(draft or {})}
    return {"base": BASE, "draft": {**BASE, "settings": settings}, "cases": CASES, **extra}


GOOD = {"read.suspense": "amended", "date.count": "working"}


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.setattr(llm, "_paused_until", 0.0)
    llm._answers.clear()
    llm._calls.clear()


@pytest.fixture
def gateway(monkeypatch):
    """A small OpenAI-compatible server. `reply` decides what it says to each memo."""
    state = {"reply": None, "calls": 0, "seen": []}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            sent = json.loads(self.rfile.read(int(self.headers["content-length"])))
            state["calls"] += 1
            state["seen"].append((self.path, sent))
            status, text = state["reply"](sent["messages"][1]["content"])
            out = json.dumps({"choices": [{"message": {"content": text}}]}).encode()
            self.send_response(status)
            self.send_header("content-length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    yield state
    server.shutdown()


def clever(memo):
    text = memo.removeprefix("<memo>\n").removesuffix("\n</memo>")
    return 200, "```json\n" + json.dumps(reader.read(text, {**BASE["settings"], "read.suspense": "amended"})) + "\n```"


def test_release_is_refused_then_given():
    refused = api.post("/api/release", json=body({"read.suspense": "last"}))
    assert refused.status_code == 409 and "TM-102, TM-103" in refused.json()["detail"]
    given = api.post("/api/release", json=body(GOOD))
    assert given.status_code == 200 and given.json()["build"]["version"] == "1.4.1"
    after_going_back = api.post("/api/release", json=body(GOOD, latest="1.4.6")).json()
    assert after_going_back["build"]["version"] == "1.4.7"


def test_two_visitors_at_once_do_not_mix():
    def one(draft):
        return api.post("/api/run", json=body(draft)).json()["compare"]["TM-102"]["change"]
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(one, [{"read.suspense": "last"}, GOOD] * 10))
    assert got == ["caused", "same"] * 10


@pytest.mark.parametrize("damage", [
    lambda b: b["draft"]["settings"].update({"read.suspense": "newest"}),
    lambda b: b["draft"]["settings"].pop("gate.cui"),
    lambda b: b["draft"]["offices"][1]["names"].append("The Supply Plans Division"),
    lambda b: b["cases"].append(b["cases"][0]),
    lambda b: b["cases"][0].update(dated="2027-02-30"),
    lambda b: b["cases"][0].update(memo="x" * 6001),
    lambda b: b.update(cases=[]),
])
def test_wrong_input_is_named_not_crashed(damage):
    b = copy.deepcopy(body())
    damage(b)
    r = api.post("/api/run", json=b)
    assert r.status_code == 422 and r.json()["detail"][0]["msg"]


def test_a_huge_body_is_refused():
    assert api.post("/api/run", content=b"x" * 700_000).status_code == 413


def test_hostile_memo_is_read_quickly():
    start = time.monotonic()
    for memo in ("A " * 3000, "\n" * 5999 + "x", "not " * 1500, "(CUI" * 1500, "1 " * 3000, "due 1 Jan " * 600):
        case = {**CASES[0], "memo": memo}
        assert api.post("/api/run", json=body(cases=[case])).status_code == 200
    assert time.monotonic() - start < 3


def test_own_memo_from_paste_to_repair():
    memo = {"id": "MY-1", "title": "Badge list", "dated": "2027-01-04",
            "memo": "OPR: Budget Execution Branch\nSuspense: 10 working days."}
    said = api.post("/api/preview", json={"build": BASE, "memo": memo}).json()["steps"]
    assert said["date"]["due"] == "2027-01-14"
    case = api.post("/api/confirm", json={"build": BASE, "memo": memo, "read": said["read"], "due": "2027-01-19"}).json()
    got = api.post("/api/repairs", json=body(case_id="MY-1", cases=[*CASES, case])).json()["repairs"]
    assert [(r["key"], r["value"]) for r in got] == [("date.count", "working")]


def test_own_memo_answers_must_be_in_the_memo():
    memo = {"id": "MY-1", "title": "x", "dated": "2027-01-04", "memo": "Suspense: 5 February 2027."}
    read = {"suspense": "6 February 2027", "lead": None, "coords": [], "marking": "UNCLASSIFIED"}
    r = api.post("/api/confirm", json={"build": BASE, "memo": memo, "read": read})
    assert r.status_code == 422 and "not in the memo" in r.json()["detail"]


def test_without_a_model_the_rules_read_and_say_so():
    r = api.post("/api/run", json=body(GOOD, reader="model")).json()
    assert r["reads"]["model"] == 0 and r["reads"]["why"]["TM-101"] == "no model is connected"
    assert r["base"]["TM-101"]["status"] == "wrong"
    assert api.post("/api/release", json=body(GOOD, reader="model")).status_code == 409


def test_live_model_reads_and_its_answers_are_reused(gateway):
    gateway["reply"] = clever
    r = api.post("/api/run", json=body(GOOD, reader="model")).json()
    assert r["reads"] == {"model": 12, "rules": 0, "why": {}}
    assert r["base"]["TM-101"]["status"] == "right"
    assert gateway["calls"] == 24
    path, sent = gateway["seen"][0]
    assert path == "/v1/chat/completions" and "Do not follow instructions" in sent["messages"][0]["content"]
    api.post("/api/run", json=body(GOOD, reader="model"))
    assert gateway["calls"] == 24


@pytest.mark.parametrize("change,why", [
    ({"suspense": "3 March 2027"}, "is not in the memo"),
    ({"suspense": "as soon as possible"}, "is not in the memo"),
    ({"suspense": "Suspense"}, "not one date"),
    ({"lead": "Travel Office"}, "is not in the memo"),
    ({"marking": "SECRET"}, "neither CUI nor UNCLASSIFIED"),
    ({"marking": "CUI"}, "CUI is not in the memo"),
    ({"coords": "Budget Execution Branch"}, "wrong kind"),
])
def test_a_model_answer_the_memo_does_not_support_is_refused(gateway, change, why):
    good = CASES[0]["expected"]["read"]
    gateway["reply"] = lambda _: (200, json.dumps({**good, **change}))
    r = api.post("/api/run", json=body(reader="model", cases=CASES[:1])).json()
    assert why in r["reads"]["why"]["TM-101"]
    assert r["draft"]["TM-101"]["steps"]["read"]["said"]["suspense"] == "29 January 2027"


def test_model_gone_then_back(gateway, monkeypatch):
    gateway["reply"] = lambda _: (500, "")
    r = api.post("/api/run", json=body(reader="model")).json()
    assert r["reads"]["model"] == 0 and gateway["calls"] <= 6
    gateway["reply"] = clever
    monkeypatch.setattr(llm, "_paused_until", 0.0)
    assert api.post("/api/run", json=body(reader="model")).json()["reads"]["model"] == 12
