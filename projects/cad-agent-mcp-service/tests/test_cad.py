import math

import pytest

from cad_agent import cad


def test_volume_and_mass_are_analytic():
    p = cad.box(80, 40, 6)
    cad.add_hole(p, 12, 20, 6)
    expected = 80 * 40 * 6 - math.pi * 9 * 6
    assert p.volume() == pytest.approx(expected)
    assert p.properties()["mass_g"] == pytest.approx(expected / 1000 * 2.70, abs=0.01)


def test_hole_must_stay_inside_and_not_overlap():
    p = cad.box(20, 20, 5)
    with pytest.raises(cad.CadError, match="outline"):
        cad.add_hole(p, 1, 10, 4)
    cad.add_hole(p, 10, 10, 6)
    with pytest.raises(cad.CadError, match="overlaps"):
        cad.add_hole(p, 12, 10, 4)


@pytest.mark.parametrize("bad", [0, -1, float("nan"), True, "9", 10**6])
def test_rejects_bad_dimensions(bad):
    with pytest.raises(cad.CadError):
        cad.box(bad, 10, 10)


def test_dfm_rules():
    p = cad.box(30, 30, 6)
    cad.add_hole(p, 2.5, 15, 3)
    cad.add_hole(p, 15, 15, 1)
    rules = {f["rule"] for f in cad.dfm_check(p)}
    assert {"min-wall", "min-hole-diameter", "hole-depth-ratio"} <= rules


def test_clean_part_has_no_findings_and_quote_scales():
    p = cad.box(60, 40, 5)
    cad.add_hole(p, 10, 10, 5)
    assert cad.dfm_check(p) == []
    one, ten = cad.quote(p, 1), cad.quote(p, 10)
    assert ten["unit_usd"] < one["unit_usd"]


def test_cylinder_outline_and_roundtrip():
    p = cad.cylinder(30, 5, "steel-1018")
    cad.add_hole(p, 30, 30, 8)
    assert cad.from_dict(p.to_dict()).properties() == p.properties()
    assert "<circle" in cad.svg(p)
