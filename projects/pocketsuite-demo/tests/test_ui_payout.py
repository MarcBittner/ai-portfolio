import re
from pathlib import Path

HTML = (Path(__file__).parent.parent / "src" / "pocketsuite_demo" / "static" / "index.html").read_text()


def test_payout_result_is_written_after_the_risk_cards_re_render():
    body = HTML.split("[data-payout]")[1].split("[data-whatif]")[0]
    assert re.search(r"await refresh\(\);\s*\$\(`#po-", body)


def test_double_tap_targets_an_unpaid_appointment_and_reports_one_response():
    body = HTML.split('$("#p-double").onclick')[1].split('$("#p-new")')[0]
    assert "UNPAID" in body and "Two taps, one response" in body
    assert "payment=-" not in HTML


def test_webhook_lists_are_not_clipped_mid_row():
    assert 'id="deliveries" style' not in HTML and 'id="journal" style' not in HTML
    assert "deliveries.slice(0, 8)" in HTML
