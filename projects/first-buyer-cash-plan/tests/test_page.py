import csv
import io
import threading
import urllib.request

import pytest

from buyercash import engine, export, server

PRICES = engine.load().assumptions["prices"]


def page(target):
    status, _, body, _ = server.respond(target)
    assert status == 200, body
    return body


def test_first_visit_has_the_question_one_button_and_no_answer():
    body = page("/")
    assert "Which buyers first, so the money lasts until they pay?" in body
    assert body.count('class="go"') == 1 and 'value="240000" checked' in body
    assert 'id="answer"' not in body


@pytest.mark.parametrize("price", PRICES)
def test_every_price_gives_an_answer_without_leftovers(price):
    body = page(f"/?price={price}&before=240000")
    assert 'id="answer"' in body
    for leftover in (">None<", "null", "undefined", "range-a", "contractor-a"):
        assert leftover not in body


def test_the_first_press_names_a_buyer_and_the_other_prices_do_not():
    assert "Sell to government test ranges first: with them" in page("/?price=240000")
    for price in (120000, 340000, 480000):
        assert "None yet: no kind of buyer" in page(f"/?price={price}")


def test_second_price_is_compared():
    body = page("/?price=480000&before=240000")
    assert "At $480,000: each trial brings twice as much" in body
    assert "may not be cut into 2 purchases" in body
    assert "The choice moves from test ranges to none yet." in body


def test_tour_has_four_stops_and_the_last_closes():
    for step, address in ((1, "price=240000"), (2, "price=240000"), (3, "price=240000"), (4, "price=480000")):
        body = page(f"/?{address}&tour={step}")
        assert f"Stop {step} of 4." in body
        assert (">Next</a>" in body) == (step < 4)


def test_a_price_not_offered_is_refused_and_other_paths_are_not_found():
    assert server.respond("/?price=1")[0] == 422
    assert server.respond("/nope")[0] == 404


def test_download_has_sentence_price_assumptions_and_36_months():
    rows = list(csv.reader(io.StringIO(server.respond("/plan.csv?price=240000")[2])))
    assert rows[0][1].startswith("Sell to") and rows[1][1] == "240000"
    assert any(r and r[0] == "Assumption" for r in rows)
    start = next(i for i, r in enumerate(rows) if r and r[0] == "Month")
    assert len(rows[start + 1 :]) == 36


def test_formula_cells_are_harmless_and_negative_amounts_stay_numbers():
    for text in ("=1+1", "+1", "-1", "@a"):
        assert export.safe_cell(text) == "'" + text
    assert export.safe_cell(-5000) == -5000


def test_served_over_http_and_health():
    running = server.make_server(0, "127.0.0.1")
    thread = threading.Thread(target=running.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{running.server_address[1]}"
        with urllib.request.urlopen(f"{base}/health", timeout=5) as answer:
            assert answer.status == 200
    finally:
        running.shutdown()
        running.server_close()
