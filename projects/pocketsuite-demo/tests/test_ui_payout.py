import re
from pathlib import Path

HTML = (Path(__file__).parent.parent / "src" / "pocketsuite_demo" / "static" / "index.html").read_text()


def test_payout_result_is_written_after_the_risk_cards_re_render():
    body = HTML.split("[data-payout]")[1].split("[data-whatif]")[0]
    assert re.search(r"await refresh\(\);\s*\$\(`#po-", body)
