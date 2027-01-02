"""What the visitor reads, over real requests, and that the proposal says the same."""

import json
import re
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from splitpicker import answer, fleet, server


@pytest.fixture(scope="module")
def answers():
    return answer.load_all()


@pytest.fixture(scope="module")
def base(answers):
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.handler(answers))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def get(base, path):
    try:
        with urllib.request.urlopen(base + path, timeout=20) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def test_health_and_page(base):
    assert get(base, "/health")[0] == 200
    status, body = get(base, "/")
    assert status == 200
    assert "Which client should get its own database first?" in body
    assert "Show me in 4 steps" in body and "const STEPS = [" in body


def test_the_answer_names_the_move_and_the_counter_example(base):
    got = json.loads(get(base, "/api/answer?set=main")[1])
    assert got["headline"].startswith("Move Lakeside. The bill falls from $")
    assert got["second"].startswith("Moving the largest client, Northfield, would raise it to $")
    assert re.fullmatch(r"We priced all 256 splits\. \d+ are cheaper than today\.", got["count"])
    assert "of 9 trials" in got["trials"]
    nobody = json.loads(get(base, "/api/answer?set=even")[1])
    assert nobody["headline"] == "Move nobody. All 255 other splits cost more."
    assert nobody["count"] == "We priced all 256 splits. None is cheaper than today."


def test_tapping_moves_the_bill_and_says_why(base):
    got = json.loads(get(base, "/api/split?set=main&moved=northfield&tap=northfield")[1])
    assert got["sentence"].endswith("Northfield's own database comes on top.")
    assert got["total"] == sum(line["amount"] for line in got["lines"])


def test_what_is_not_there_is_refused(base):
    assert get(base, "/api/split?moved=nobody-at-all")[0] == 422
    assert get(base, "/api/view?set=other")[0] == 422
    assert get(base, "/api/split?moved=" + "x" * 400)[0] == 422
    assert get(base, "/../plan.py")[0] == 404


def test_the_proposal_carries_the_pages_figures(base):
    page = json.loads(get(base, "/api/split?set=main&moved=lakeside")[1])
    status, text = get(base, "/api/proposal.html?set=main")
    assert status == 200
    for figure in [page["total"], page["one_time"], page["first_month"], *(x["amount"] for x in page["lines"]),
                   *(x["amount"] for x in page["today_lines"])]:
        assert f"${figure:,}" in text
    assert f"after {page['weeks']} weeks" in text
    assert text.count("Way back:") == 5
    assert "drop the partition" in text.lower() or "Drop the partition" in text
    assert "Stop if the trial prices it above $" in text


def test_the_proposal_for_nobody_has_no_steps(base):
    text = get(base, "/api/proposal.html?set=even")[1]
    assert "Move nobody" in text and "Way back:" not in text and "New bill" not in text


def test_the_stored_count_of_200_platforms_is_what_the_code_gives():
    assert fleet.count() == json.loads(fleet.OUT.read_text())
