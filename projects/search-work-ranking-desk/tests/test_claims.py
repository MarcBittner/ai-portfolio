import pytest

from rankdesk.claims import check


@pytest.mark.parametrize("text,sells,level", [
    ("Berberine: the natural Ozempic", True, "stop"),
    ("Magnesium that treats migraines", True, "stop"),
    ("Berberine for type 2 diabetes", True, "stop"),
    ("Electrolytes to fight the keto flu", True, "stop"),
    ("Magnesium glycinate supports restful sleep", True, "review"),
    ("Magnesium glycinate, 120 capsules", True, "clear"),
    (("Magnesium glycinate, 120 capsules. This product is not intended to diagnose, treat, cure, or prevent any "
     "disease."), True, "clear"),
    ("What insulin resistance is and how it is tested", False, "review"),
    ("Five keto treats for the weekend", False, "clear"),
    ("Keto treats, 12 bars", True, "clear"),
    ("Clinically proven vitamin D", False, "review"),
    ("Support team hours", False, "clear"),
    ("", True, "clear"),
])
def test_wording_is_sorted_by_risk(text, sells, level):
    assert check(text, sells)["level"] == level


def test_the_disclaimer_does_not_excuse_a_disease_claim():
    out = check("Cures gout. Not intended to diagnose, treat, cure or prevent any disease.", True)
    assert out["level"] == "stop" and out["findings"][0]["phrase"] == "Cures gout"


def test_disease_and_action_in_different_sentences_are_not_joined():
    out = check("Learn about gout. Stop by the clinic.", False)
    assert [f["phrase"] for f in out["findings"]] == ["gout"]
