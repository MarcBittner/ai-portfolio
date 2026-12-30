import pytest

from signoff import core


def step(state, **action):
    return core.act(state["id"], state["trail"], action)


def fixed():
    s = core.view("CHG-101", [])
    for name in ("link", "session", "test", "reviewer"):
        s = step(s, kind="fix", fix=name)
    return s


def sign(s, who):
    return step(s, kind="sign", who=who, pin=core.PIN)


def test_release_needs_every_gate_and_both_signatures():
    s = fixed()
    assert not s["releasable"]
    s = sign(s, "Dev B")
    assert not s["releasable"]
    assert sign(s, "QA Lead")["releasable"]


def test_author_and_wrong_pin_cannot_sign():
    s = fixed()
    with pytest.raises(core.Refused, match="cannot sign"):
        sign(s, "Dev A")
    with pytest.raises(core.Refused, match="pin"):
        step(s, kind="sign", who="Dev B", pin="0000")


def test_no_signature_while_a_gate_is_open():
    with pytest.raises(core.Refused, match="Signing is closed"):
        sign(core.view("CHG-103", []), "QA Lead")


def test_a_later_edit_voids_the_signatures():
    s = sign(sign(fixed(), "Dev B"), "QA Lead")
    s = step(s, kind="fix", fix="link", value="URS-99")
    assert not s["releasable"]


def test_altered_trail_blocks_the_record():
    s = sign(sign(fixed(), "Dev B"), "QA Lead")
    s["trail"][0]["value"] = "URS-000"
    seen = core.view(s["id"], s["trail"])
    assert seen["broken_at"] == 1 and not seen["releasable"]
    with pytest.raises(core.Refused):
        sign(seen, "QA Lead")


def test_trail_cannot_move_to_another_change():
    s = fixed()
    assert core.view("CHG-103", s["trail"])["broken_at"] == 1


def test_faster_with_more_escaped_defects_is_not_a_gain():
    verdicts = {line["line"].split()[0]: line["verdict"] for line in core.impact()}
    assert "quality fell" in verdicts["Bench"]
    assert "quality held" in verdicts["Stability"]
    assert "Not adopted" in verdicts["Instrument"]
