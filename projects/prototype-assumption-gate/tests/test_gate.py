import pytest

from promogate import gate

EXPECTED = {
    ("orbit", "rk4"): {"Energy stays bounded over 300 orbits"},
    ("orbit", "reuse"): set(),
    ("heat", "bigstep"): {
        "No point ever gets colder than the coldest start",
        "Peak temperature agrees with a fine reference",
    },
    ("heat", "implicit"): set(),
    ("decay", "perworker"): {"The answer does not depend on how many workers ran it"},
    ("decay", "perblock"): set(),
}


@pytest.mark.parametrize("key", sorted(EXPECTED))
def test_rewrite_passes_the_usual_test_and_breaks_only_what_it_should(key):
    result = gate.evaluate(*key)
    assert result["unit_passed"]
    assert set(result["failed"]) == EXPECTED[key]


@pytest.mark.parametrize("cap", [c.id for c in gate.CAPABILITIES])
def test_prototype_meets_its_own_assumptions_and_is_never_a_release(cap):
    result = gate.evaluate(cap, "prototype")
    assert result["failed"] == []
    assert not result["promotable"]


def test_provenance_is_reproducible():
    first = gate.evaluate("decay", "perblock")["provenance"]
    gate.evaluate.cache_clear()
    assert gate.evaluate("decay", "perblock")["provenance"] == first
