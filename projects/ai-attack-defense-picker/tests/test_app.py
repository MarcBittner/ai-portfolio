import json
import re

import pytest
from fastapi.testclient import TestClient

from defpick import count, model
from defpick.main import app

client = TestClient(app)
ITEMS = [row["id"] for row in model.load("1")["items"]]


def get(quarter="1", first=""):
    return client.get("/api/run", params={"quarter": quarter, "first": first}).json()


def visible(html: str) -> str:
    return re.sub(r"<style>.*?</style>|<title>.*?</title>|<[^>]+>", " ", html, flags=re.DOTALL)


def test_health():
    assert client.get("/health").status_code == 200


def test_the_prepared_quarter_has_a_clear_plan_with_open_threats():
    run = get()
    assert run["sentence"].startswith("Build these") and "stay open" in run["sentence"]
    assert not run["sure"]["close"] and len(run["open"]) == 2


def test_the_voice_detector_costs_more_than_it_gives_and_says_when_it_would_not():
    run = get(first="voice_detector")
    assert "voice_detector" == run["chosen"][0]["id"]
    assert "pushes out" in run["change"]["price"]
    assert "call-back" in run["change"]["reason"]
    assert re.search(r"would come into the plan if call-backs are missed in more than \d+", run["change"]["worth"])


def test_the_stated_threshold_is_where_the_item_comes_in():
    from defpick import report
    from defpick.engine import Engine

    worth = get(first="voice_detector")["change"]["worth"]
    share = int(re.search(r"more than (\d+)", worth).group(1))
    e = report.engine("1")
    effect = e.item["callback"]["effects"][0]
    miss = 1 - e.share("callback", effect)
    for missed, comes_in in ((share, False), (share + 1, True)):
        shares = 1 - (miss * missed / 100 / miss.mean()).clip(0, 1)
        plan = Engine(e.data, {e.key("callback", effect): shares}).best()
        assert ("voice_detector" in plan) is comes_in


def test_the_second_quarter_is_too_close_to_call_and_names_a_test():
    run = get("2")
    assert run["sentence"].startswith("Too close to call between these two")
    assert run["sure"]["runner"] and re.search(r"try “.+” \d+ times", run["sure"]["test"]["text"])


@pytest.mark.parametrize("quarter,first", [("1", ""), ("2", "")] + [("1", name) for name in ITEMS])
def test_every_figure_on_the_board_page_is_the_one_on_the_screen(quarter, first):
    run = get(quarter, first)
    html = client.get("/board", params={"quarter": quarter, "first": first}).text
    text = " ".join(visible(html).split())
    assert f"from {run['today']} to {run['after']} million" in text
    assert f"from {run['today']} to {run['after']} million" in run["sentence"]
    assert f"We build ({run['weeks_used']} weeks)" in text
    for step in run["chosen"]:
        assert f"{step['tag']}: {step['weeks']} weeks".replace("'", "&#x27;") in text
    for row in run["open"]:
        assert row["carrier"] in text
    assert f"in {run['sure']['still_best']} of {run['sure']['draws']} draws" in text
    for threat in run["threats"]:
        assert f"→{threat['after']['mean']:.1f}</text>" in html
    assert len(text.split()) <= 200, len(text.split())
    assert "safe" not in text.lower()


def test_no_internal_id_or_empty_value_reaches_the_reader():
    for first in ["", *ITEMS]:
        run = get(first=first)
        words = [run["sentence"], run["ranking"], *(run["change"] or {}).values()]
        text = json.dumps(words) + visible(client.get("/board", params={"first": first}).text)
        for bad in [*ITEMS, "None ", "null", "undefined", "letter_data"]:
            if "_" in bad or bad in ("null", "undefined"):
                assert bad not in text


def test_a_made_up_item_or_quarter_is_refused():
    assert client.get("/api/run", params={"first": "<script>"}).status_code == 422
    assert client.get("/api/run", params={"quarter": "9"}).status_code == 422
    assert client.get("/board", params={"first": "x" * 100}).status_code == 422


def test_the_file_can_be_downloaded():
    response = client.get("/data.yaml")
    assert "attachment" in response.headers["content-disposition"] and "items:" in response.text


def test_the_stored_count_is_what_the_code_gives():
    stored = json.loads((model.DATA / "count.json").read_text())
    assert count.compare() == stored
    assert all(row["plan_worse"] == 0 for row in stored)
