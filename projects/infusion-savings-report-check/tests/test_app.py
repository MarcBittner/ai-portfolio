"""The whole build on a small world, then the rules the report has to keep and the pages over real HTTP."""

import json
import threading
import urllib.error
import urllib.request
from datetime import date

import pytest

from infusionsave import build, server, world


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    # "build" also runs the dbt unit tests: late, reversed, doubled and missing bills.
    return build.build(world.make(employers=40), tmp_path_factory.mktemp("w"), "build")


def test_groups_add_up_to_every_due_infusion_and_to_the_cent(result):
    for report in result["waits"].values():
        assert sum(len(g["rows"]) for g in report["groups"]) == report["due"]
        assert sum(g["cents"] for g in report["groups"]) == report["figure_cents"]
        assert report["low_cents"] <= report["figure_cents"] <= report["high_cents"]
        assert all(r["cents"] == 0 for g in report["groups"] if g["key"] == "open" for r in g["rows"])


def test_difference_to_october_is_fully_explained(result):
    assert result["waits"]["0"]["october"] is None
    for wait in ("1", "2", "3", "6"):
        report = result["waits"][wait]
        assert sum(c["cents"] for c in report["changes"]) == report["october"]["difference_cents"]


def test_what_was_said_too_early_is_taken_back_with_its_reason(result):
    reasons = [line["reason"] for line in result["waits"]["3"]["lines"]]
    assert sum(r.startswith("A hospital bill arrived") for r in reasons) >= 3
    assert any("bad reaction" in r for r in reasons)
    assert any("sent it again" in r for r in reasons)


def test_a_missed_infusion_counts_nothing(result):
    missed = [r for g in result["waits"]["3"]["groups"] for r in g["rows"] if r["what"] == "Known to be missed."]
    assert all(r["cents"] == 0 for r in missed)


def test_waiting_longer_leaves_less_unsaid(result):
    unsaid = [result["count"][w]["unsaid_cents"] for w in ("0", "1", "3", "6")]
    assert unsaid == sorted(unsaid, reverse=True)
    assert result["count"]["6"]["days"] == (date(2027, 3, 31) - date(2026, 9, 30)).days


def test_pages_refuse_what_they_do_not_know(result):
    http = server.make_server(result, 0)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{http.server_address[1]}"

    def get(path):
        try:
            with urllib.request.urlopen(base + path, timeout=10) as res:
                return res.status, res.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    assert get("/health")[0] == 200
    assert b"Check the savings report" in get("/")[1]
    assert json.loads(get("/api/report?wait=0")[1])["report"]["said_on"] == "30 September"
    assert get("/api/report?wait=99")[0] == 422
    assert get("/etc/passwd")[0] == 404
    # A failed request leaves the server answering.
    assert get("/api/report")[0] == 200
    http.shutdown()
