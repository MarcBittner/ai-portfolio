"""The twelve pilots on the page, the pages written from them, and a second, plain sum of the effect."""

import csv
import itertools
import re
import statistics
from html import unescape
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from paidoff import view
from paidoff.api import app
from paidoff.run import best_three, load_ideas, run

client = TestClient(app)
DATA = Path(__file__).parent.parent / "src" / "paidoff" / "data"
IDS = [i["id"] for i in load_ideas()]


def text_of(html):
    return unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(svg|head)\b.*?</\1>", " ", html, flags=re.S)))


def test_the_four_stories_come_out_of_the_weeks_and_logs():
    ideas = run()
    assert view.start() == ["forecast", "visits", "tender"]
    forecast = ideas["forecast"]
    assert (forecast.log.changed, forecast.log.suggested) == (9, 1140)
    assert forecast.m.low > 0 and forecast.verdict == "Stop"  # the accuracy is real, the money is not
    assert view.figures("forecast")["needed"] == "1 in 5"
    visits = ideas["visits"]
    assert visits.m.before_after > 0 and visits.m.without > 0.8 * visits.m.before_after and visits.verdict == "Stop"
    calls = ideas["calls"]
    assert calls.hours > 10_000 and calls.value < 0 and calls.verdict == "Stop"
    assert "invoices" in best_three(ideas.values()) and ideas["invoices"].promised < 1_500_000
    assert not ideas["repair"].m.can_tell and ideas["repair"].verdict == "Measure longer"
    assert {i.verdict for i in ideas.values()} == {"Scale", "Measure longer", "Stop"}
    assert view.total(view.start())[0] < view.total(best_three(ideas.values()))[0] < sum(
        ideas[k].promised for k in view.start())


def test_effect_against_a_slow_second_sum():
    rows = {}
    with open(DATA / "weeks.csv", newline="") as f:
        for r in csv.DictReader(f):
            site = rows.setdefault((r["idea"], r["group"], r["site"]), {})
            site.setdefault(r["period"], []).append(float(r["value"]))
    for idea in run().values():
        change = {"with": [], "without": []}
        for (key, group, _), periods in rows.items():
            if key == idea.id:
                change[group].append(statistics.fmean(periods["before"]) - statistics.fmean(periods["with pilot"]))
        assert (len(change["with"]), len(change["without"])) == (4, 8)
        assert idea.m.effect == pytest.approx(statistics.fmean(change["with"]) - statistics.fmean(change["without"]))
        se = (statistics.variance(change["with"]) / 4 + statistics.variance(change["without"]) / 8) ** 0.5
        assert idea.m.se == pytest.approx(se)


def test_the_swap_line_is_the_difference_of_two_full_runs():
    first = client.get("/api/view").json()
    after = client.get("/api/view", params={"three": "orders,visits,tender", "was": ",".join(first["chosen"])}).json()
    gain = view.total(["orders", "visits", "tender"])[0] - view.total(first["chosen"])[0]
    assert after["swap"] == f"Taking the order reader in place of the sales forecast adds {view.dollars(gain)} a year."
    back = client.get("/api/view", params={"three": ",".join(first["chosen"]), "was": "orders,visits,tender"}).json()
    assert back["swap"].endswith(f"takes away {view.dollars(gain)} a year.")


@pytest.mark.parametrize("three", ["forecast,visits,tender", "orders,invoices,scrap", "repair,calls,complaints"])
def test_every_figure_on_the_board_page_leads_to_its_sum_and_matches_the_screen(three):
    chosen = three.split(",")
    board = client.get("/board", params={"three": three}).text
    screen = client.get("/api/view", params={"three": three}).json()
    links = re.findall(r'<a href="(/sum/(\w+)\?three=[\w,]+)#(\w+)">([^<]+)</a>', board)
    assert links
    for url, idea, key, shown in links:
        page = client.get(url).text
        there = re.search(rf'<b id="{key}">([^<]+)</b>', page)
        assert there and there.group(1) == shown, (url, key)
        if idea != "total":
            row = next(r for r in screen["ideas"] if r["id"] == idea)
            assert row["figures"][key] == shown
    if len([k for k in chosen if run()[k].value is not None]) == 3:
        assert screen["sentence"].split("support ")[1].startswith(dict((k, v) for _, i, k, v in links
                                                                      if i == "total")["total"])
    # Outside the links only the two dates and the "per 1,000" of a unit may hold digits.
    plain = text_of(re.sub(r"<a\b.*?</a>", " ", board, flags=re.S))
    for fixed in [view.FINANCE_CHECK, view.LONGER_UNTIL, *(i.unit for i in run().values())]:
        plain = plain.replace(fixed, "")
    assert re.findall(r"\d+", plain) == []


def test_board_page_stays_under_200_words_for_every_choice_of_three():
    most = max(len([w for w in text_of(client.get("/board", params={"three": ",".join(c)}).text).split()
                    if re.search(r"\w", w)])
               for c in itertools.combinations(IDS, 3))
    assert most <= 200, most


def test_bad_addresses_are_refused_and_downloads_hold_one_idea():
    for three in ("forecast,forecast,visits", "forecast,nothing,visits", "forecast,visits,tender,orders"):
        assert client.get("/api/view", params={"three": three}).status_code == 422
    assert client.get("/board", params={"three": "forecast"}).status_code == 422
    assert client.get("/sum/nothing").status_code == 404
    log = client.get("/data/forecast/log.csv").text.splitlines()
    assert len(log) == 1141 and all(line.startswith("forecast,") for line in log[1:])
    assert client.get("/health").json() == {"ok": True}
    assert "Show what the pilots proved" in client.get("/").text


def test_the_board_page_says_when_a_chosen_idea_should_not_scale():
    assert client.get("/board").text.count("Our advice: stop.") == 2
    assert "Our advice" not in client.get("/board", params={"three": "orders,invoices,scrap"}).text
