"""What a draft may say: only facts on file, only facts the customer may hear."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from desk import desk, message, person, plan, usage

from doubtdesk import draft
from doubtdesk.rules import view
from doubtdesk.sample import workspace


def facts():
    ws = desk(people=[person(), person("Birch Labs", "birch.example", name="Li Moss")], billing=[plan()],
              product=[usage(41)], messages=[message("expand")])
    return view(ws)["messages"][0]


GOOD = ("Hi Ana,\n\nAlder Foods now stores 41 TB of the 50 TB in its plan. That is 82%. "
        "Shall we look at the next plan size together?")


def test_a_text_with_facts_on_file_passes():
    m = facts()
    assert draft.faults(GOOD, m) == []
    assert draft.faults(m["draft"], m) == []


@pytest.mark.parametrize("bad, says", [
    ("You would save 30%.", "30%"),
    ("You store 82 TB.", "82 TB"),
    ("You could store twice as much.", "twice"),
    ("It is at eighty percent.", "eighty"),
    ("Let us talk on 3 March 2027.", "3 March"),
    ("Let us talk on March 3.", "March 3"),
    ("We saw you on our pricing page.", "pricing page"),
    ("Sorry about the open ticket.", "ticket"),
    ("The next size is free.", "free"),
    ("Birch Labs does this too.", "Birch Labs"),
    ("Li Moss told us so.", "Li Moss"),
    ("See www.offer.example for more.", "link"),
    ("You store ４４ TB.", "44 TB"),
    ("You would sa\u200bve.", "hidden"),
    ("Your peers at Birch do this too.", "Birch"),
    ("Your peers at Globex do this too.", "Globex"),
])
def test_a_text_with_anything_else_is_refused(bad, says):
    found = draft.faults(GOOD + " " + bad, facts())
    assert any(says.lower() in f.lower() for f in found), found


def test_ordinary_capitals_are_no_names():
    fine = "\n\nWould Tuesday suit you? I can also show your IT team how it works.\nKind regards"
    assert draft.faults(GOOD + fine, facts()) == []


def test_name_company_question_and_length_are_required():
    m = facts()
    assert draft.faults("Hello there.", m) != []
    assert any("question" in f for f in draft.faults(GOOD.replace("?", "."), m))
    assert any("words" in f for f in draft.faults(GOOD + " and so on" * 60, m))
    assert draft.faults("", m) != []


def test_every_sample_draft_passes_its_own_check():
    for m in view(workspace())["messages"]:
        if m["draft"]:
            assert draft.faults(m["draft"], m) == [], m["id"]


def test_a_model_text_is_used_only_when_it_passes():
    m = facts()
    assert draft.write(m, ask=lambda *_: GOOD)["by"] == "model"
    bad = draft.write(m, ask=lambda *_: GOOD + " You save 30%.")
    assert (bad["by"], bad["text"]) == ("template", m["draft"])
    assert any("30%" in f for f in bad["refused"])


def test_a_refused_model_text_gets_one_second_try():
    answers = iter([GOOD + " You save 30%.", GOOD])
    got = draft.write(facts(), ask=lambda *_: next(answers))
    assert got["by"] == "model" and got["tries"] == 2


def test_no_gateway_or_a_dead_one_gives_the_template(monkeypatch):
    m = facts()
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert draft.write(m)["by"] == "template"
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    got = draft.write(m)
    assert got["by"] == "template" and "did not answer" in got["note"]


@pytest.mark.parametrize("answer, by", [(GOOD, "model"), (GOOD + " It is free.", "template"), (None, "template")])
def test_the_gateway_is_asked_over_http(monkeypatch, answer, by):
    asked = []

    class Gateway(BaseHTTPRequestHandler):
        def do_POST(self):
            asked.append((self.path, json.loads(self.rfile.read(int(self.headers["content-length"])))))
            out = json.dumps({"choices": [{"message": {"content": answer}}]} if answer else ["odd"]).encode()
            self.send_response(200)
            self.send_header("content-length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    got = draft.write(facts())
    server.shutdown()
    server.server_close()
    assert got["by"] == by
    assert asked[0][0] == "/v1/chat/completions"
    sent = json.dumps(asked[0][1])
    assert "Alder Foods" in sent and "ana@alder.example" not in sent and "Birch" not in sent
