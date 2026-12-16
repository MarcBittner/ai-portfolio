import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "src" / "protex_fleet" / "static"
LINE = "Independent portfolio demo built for Protex AI; not affiliated with Protex AI and not their product."


def front_end() -> str:
    return "\n".join(p.read_text() for p in STATIC.iterdir())


def test_front_end_is_clean():
    src = front_end().lower()
    for bad in ("fallback", "qwen", "small model", "localhost", "127.0.0.1"):
        assert bad not in src
    assert not re.search(r"https?://", src)
    assert "synthetic" in src
    assert "rules engine (no model)" in src
    assert LINE in (STATIC / "index.html").read_text()


def test_readme_sections_and_line():
    text = (ROOT / "README.md").read_text()
    assert "Why this fits Protex AI" in text and "Technical details" in text and LINE in text


def test_deploy_contract_files():
    assert "USER app" in (ROOT / "Dockerfile").read_text()
    assert "MEM=" in (ROOT / "oracle.conf").read_text()
    walk = json.loads((ROOT / "verify-walk.json").read_text())
    assert walk["company"] == "Protex AI" and walk["steps"]
    assert not [p for p in ROOT.rglob("*") if "logo" in p.name.lower()]


def test_cost_rows_label_each_day_figure():
    js = (STATIC / "app.js").read_text()
    assert "Day ${d.day} $${d.total}" in js
