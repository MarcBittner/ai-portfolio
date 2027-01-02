"""The count on the page is run again and must come out the same."""

import json
from pathlib import Path

from collection import forty_build, generate

DATA = Path(__file__).resolve().parents[1] / "src" / "collection" / "data"


def test_the_record_on_the_page_comes_from_the_generator():
    rows = generate.record(generate.shown_brand(), generate.SHOWN)
    assert generate.to_csv(rows) == (DATA / "last_season.csv").read_text()


def test_the_forty_brands_come_out_the_same():
    saved = json.loads((DATA / "forty.json").read_text())["brands"]
    assert len(saved) == 40 and min(b["seed"] for b in saved) >= forty_build.FIRST_SEED
    for brand in saved:
        again = forty_build.judge(brand["seed"])
        assert json.loads(json.dumps(again)) == brand, brand["seed"]
    for kind, count in forty_build.QUOTA.items():
        assert sum(b["type"] == kind for b in saved) == count
