from pathlib import Path

INDEX = Path(__file__).resolve().parents[1] / "src" / "platsec" / "static" / "index.html"


def test_guided_strip_present():
    html = INDEX.read_text(encoding="utf-8")
    assert html.count('class="tryit-b"') == 3
    assert 'id="tryit-look"' in html and 'id="threats"' in html
