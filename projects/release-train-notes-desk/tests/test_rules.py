from datetime import date

from relnotes import rules
from relnotes.data import sample

TODAY = date(2027, 1, 4)


def features(state, rid):
    return {f["id"]: f for r in rules.board(state, TODAY)["releases"] if r["id"] == rid for f in r["features"]}


def test_working_days_skips_weekends():
    assert rules.working_days(date(2027, 1, 8), date(2027, 1, 11)) == 1


def test_sample_release_is_held():
    state = sample(TODAY)
    mine = features(state, "27.1")
    assert mine["HUB-107"]["status"] == "Will miss"
    assert "Needs HUB-107, which is not ready" in mine["HUB-109"]["reasons"]
    assert rules.board(state, TODAY)["releases"][0]["verdict"] == "Hold"


def test_moving_an_item_leaves_its_dependent_exposed():
    state = sample(TODAY)
    next(f for f in state["features"] if f["id"] == "HUB-107")["release"] = "27.2"
    assert "Needs HUB-107, which now ships in 27.2" in features(state, "27.1")["HUB-109"]["reasons"]


def test_draft_check_finds_scope_drift():
    draft = "- a (HUB-101)\n- b (HUB-115)\n- c (HUB-999)\n- no number"
    found = "\n".join(rules.check_draft(sample(TODAY), "27.1", draft, TODAY)["problems"])
    assert "HUB-115 is announced but ships in 27.2" in found
    assert "HUB-999 is announced but does not exist" in found
    assert "cannot be traced" in found
    assert "HUB-112 is in the release but the draft leaves it out" in found


def test_generated_notes_pass_their_own_check_once_ready():
    state = sample(TODAY)
    for f in state["features"]:
        f.update(build_days=0, blocker=None, checks=list(rules.CHECKS))
    text = rules.notes(state["releases"][0], state["features"])["notes"]
    assert rules.check_draft(state, "27.1", text, TODAY) == {"ok": True, "problems": []}
