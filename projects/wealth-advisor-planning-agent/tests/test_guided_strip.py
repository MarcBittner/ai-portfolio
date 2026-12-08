from pathlib import Path

INDEX = Path(__file__).resolve().parents[1] / "src" / "wealth_agent" / "static" / "index.html"


def test_page_has_the_three_tabs_and_scenario_notes():
    html = INDEX.read_text(encoding="utf-8")
    for tab in ('data-tab="run"', 'data-tab="eval"', 'data-tab="why"'):
        assert tab in html
    for scenario in ("routine", "risky", "injection", "resume", "leak"):
        assert f"{scenario}:" in html
