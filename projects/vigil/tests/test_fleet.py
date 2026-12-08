import json
from pathlib import Path

from vigil import config

ROOT = Path(__file__).resolve().parents[3]


def test_fleet_matches_live_urls():
    live = json.loads((ROOT / "scripts" / "live-urls.json").read_text())
    fleet = {t.slug: t.url for t in config.SEED_TARGETS if not t.self_monitor}
    assert fleet == {k: v for k, v in live.items() if k != "vigil"}


def test_self_target_present():
    assert [t.slug for t in config.SEED_TARGETS if t.self_monitor] == ["vigil"]
