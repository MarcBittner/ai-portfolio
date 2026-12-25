import json
from pathlib import Path

import pytest

from vigil import config

ROOT = Path(__file__).resolve().parents[3]


def test_fleet_matches_live_urls():
    live = json.loads((ROOT / "scripts" / "live-urls.json").read_text())
    fleet = {t.slug: t.url for t in config.SEED_TARGETS if not t.self_monitor}
    assert fleet == {k: v for k, v in live.items() if k != "vigil"}


def test_self_target_present():
    assert [t.slug for t in config.SEED_TARGETS if t.self_monitor] == ["vigil"]


def test_overrides_reference_live_slugs():
    live = json.loads((ROOT / "scripts" / "live-urls.json").read_text())
    over = json.loads((Path(config.__file__).parent / "fleet-overrides.json").read_text())
    assert set(over) <= set(live)


def test_image_build_ships_live_urls():
    assert "live-urls.json" in (ROOT / "projects" / "vigil" / "Dockerfile").read_text()
    wf = ROOT / ".github" / "workflows" / "oracle-image.yml"
    if not wf.exists():
        pytest.skip("this checkout holds the project alone")
    assert "scripts/live-urls.json" in wf.read_text()
