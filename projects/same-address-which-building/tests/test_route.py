from whichbuilding.gateway import PROMPT, Gateway
from whichbuilding.pairs import second_town
from whichbuilding.proof import proven

CHECKED = second_town()[0]
GATEWAY = Gateway(CHECKED)


def fake(entries: dict, verdicts: dict) -> Gateway:
    g = Gateway(CHECKED)
    clean = {"checked": 140, "decided": 140, "wrong": 0}
    g.proof = {size: {"letter": clean} if ok else {} for size, ok in entries.items()}
    g.verdicts = {size: {"p": v} for size, v in verdicts.items()}
    return g


def test_the_cheapest_proven_model_is_asked_first():
    g = fake({"small": True, "large": True}, {"small": "same", "large": "different"})
    assert g.route("p", "text", "letter", 5)[:2] == ("same", "small")


def test_cannot_tell_goes_to_the_next_proven_model_and_both_calls_are_billed():
    g = fake({"small": True, "large": True}, {"small": "cannot_tell", "large": "different"})
    verdict, who, calls = g.route("p", "text", "letter", 5)
    assert (verdict, who, [c["who"] for c in calls]) == ("different", "large", ["small", "large"])
    assert all(c["cents"] > 0 for c in calls)


def test_no_proven_model_leaves_the_record_open():
    g = fake({"small": False, "large": False}, {"small": "same", "large": "same"})
    assert g.route("p", "text", "letter", 5) == (None, "nobody", [])


def test_a_pair_without_a_recorded_verdict_is_left_open():
    g = fake({"small": True, "large": True}, {})
    g.verdicts = {"small": {}, "large": {}}
    assert g.route("p", "text", "letter", 5)[:2] == (None, "nobody")


def test_too_many_cannot_tells_take_the_kind_away():
    assert not proven({"checked": 140, "decided": 111, "wrong": 0}, 10)
    assert proven({"checked": 140, "decided": 112, "wrong": 0}, 10)


def test_every_pair_has_a_recorded_verdict():
    for size, got in GATEWAY.verdicts.items():
        assert {i for i, *_ in CHECKED} <= set(got), size


def test_one_changed_word_in_the_prompt_and_every_kind_is_unproven():
    assert any(proven(e, 10) for e in GATEWAY.proof["large"].values())
    changed = Gateway(CHECKED, prompt=PROMPT.replace("building", "property", 1))
    assert not any(proven(e, 10) for size in changed.proof for e in changed.proof[size].values())
    assert changed.verdicts == {"small": {}, "large": {}}


def test_a_looser_bar_never_takes_away_a_proof():
    for kinds in GATEWAY.proof.values():
        for entry in kinds.values():
            assert proven(entry, 2) <= proven(entry, 5) <= proven(entry, 10)
