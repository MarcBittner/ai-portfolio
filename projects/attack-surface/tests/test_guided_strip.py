from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "src" / "attack_surface" / "static" / "index.html"


def test_try_this_strip_present():
    html = INDEX.read_text(encoding="utf-8")
    assert html.count('class="tryit-b"') == 3
    assert 'id="tryit-look"' in html
    assert html.count('"look":') == 3
