"""The committed data file: one mark for each county, counted facts, dots that never touch."""
import json
import math
import re
from pathlib import Path

import pytest
from test_layout import overlaps

from countypeak.rules import YEARS, facts, peak

ROOT = Path(__file__).parents[1]
ATLAS = json.loads((ROOT / "src/countypeak/data/atlas.json").read_text())
COUNTIES = ATLAS["counties"]
TOP = [peak(c[3]) for c in COUNTIES]


def test_one_mark_for_each_county():
    codes = [c[0] for c in COUNTIES]
    assert len(codes) == len(set(codes)) == len(ATLAS["rings"]) == 3143
    assert {"02063", "02066"} <= set(codes) and "02261" not in codes
    assert all(rings and len(rings[0]) >= 6 for rings in ATLAS["rings"])
    assert not any(code.startswith("72") for code in codes)


def test_facts_are_the_counted_ones():
    counted = facts([{"counts": c[3], "since": c[4]} for c in COUNTIES])
    assert ATLAS["facts"] == counted
    assert counted["past"] > counted["counties"] / 2, "the heading says most counties are past their peak"
    assert counted["peopleAtLargest"] > counted["people"] / 2, "and that most Americans do not live there"


@pytest.mark.parametrize("fips, year, count, now", [
    ("20089", 1900, 19420, 2932),
    ("29510", 1950, 856796, 301578),
    ("26163", 1970, 2666751, 1793561),
])
def test_counties_the_page_names(fips, year, count, now):
    counts = next(c[3] for c in COUNTIES if c[0] == fips)
    assert (peak(counts), counts[YEARS.index(year)], counts[-1]) == (year, count, now)


@pytest.mark.parametrize("width", ["wide", "narrow"])
def test_every_dot_sits_over_its_census_without_touching_another(width):
    lay = ATLAS["layout"][width]
    spacing = lay["columns"][1] - lay["columns"][0]
    radii = {"pile": [lay["radius"]] * 3143, "people": [math.sqrt(lay["k"] * c[3][-1]) for c in COUNTIES]}
    for picture, rs in radii.items():
        xs, ys = lay[picture][::2], lay[picture][1::2]
        assert len(xs) == 3143
        assert overlaps(xs, ys, rs) <= 0.015, picture  # positions are kept to hundredths
        for x, y, r, top in zip(xs, ys, rs, TOP):
            assert abs(x - lay["columns"][YEARS.index(top)]) + r <= spacing / 2 + 0.02
            assert 0 <= y - r and y + r <= lay["base"] + 0.02


def test_every_source_has_address_date_and_checksum():
    listed = json.loads((ROOT / "data/sources.json").read_text())
    assert listed == ATLAS["sources"] and len(listed) == 7
    for s in listed:
        assert s["url"].startswith("https://") and re.fullmatch(r"\d{4}-\d\d-\d\d", s["fetched"])
        assert re.fullmatch(r"[0-9a-f]{64}", s["sha256"])


def allowed_numbers():
    f = ATLAS["facts"]
    within = round(100 * f["pastWithinBorders"] / f["dated"])
    shares = [100 * f["peopleAtLargest"] / f["people"], 100 * f["peoplePeakedBy1950"] / f["people"]]
    counted = [f["counties"], f["past"], f["peakedBy1950"], f["byCensus"][-1], f["grew2010s"], f["dated"],
               f["peakBeforeBorderChange"], f["pastWithinBorders"], within, f["counties"] - f["dated"],
               round(100 * f["grew2010s"] / f["counties"]), round(100 * f["past"] / f["counties"])]
    spot = [19420, 2932, 856796, 301578, 2666751, 1793561]
    return {f"{n:,}" for n in counted + spot + f["byCensus"]} | {f"{x:.1f}" for x in shares}


def test_the_readme_states_only_counted_numbers():
    text = (ROOT / "README.md").read_text()
    # Version numbers are not counts.
    text = re.sub(r"\(http[^)]*\)|https?://\S+|```.*?```|<!--.*?-->|Python 3\.11", " ", text, flags=re.DOTALL)
    stated = re.findall(r"(?<![\w.#-])(\d{1,3}(?:,\d{3})+|\d+\.\d)(?![\w-]|\.\d)", text)
    assert stated, "the README states its finding in numbers"
    assert set(stated) - allowed_numbers() == set()


def test_the_page_types_no_counted_figure():
    figures = {n.replace(",", "") for n in allowed_numbers() if len(n) >= 4}
    for path in (ROOT / "web/src").glob("*.ts*"):
        if ".test." not in path.name:
            found = set(re.findall(r"(?<![\w.#])\d[\d,_]{2,}", path.read_text()))
            assert not {n.replace(",", "").replace("_", "") for n in found} & figures, path.name
