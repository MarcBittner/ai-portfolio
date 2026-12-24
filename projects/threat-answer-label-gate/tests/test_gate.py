import pytest

from answergate.gate import export, label, recheck
from answergate.sample import CASES, NEWEST, pack

BEFORE = "2026-05-14"
GOOD, POOR = {"accuracy": 5, "usefulness": 5}, {"accuracy": 1, "usefulness": 1}


def body(name, choice, a=GOOD, b=POOR, as_of=NEWEST, **more):
    c = next(c for c in CASES if c["id"] == name)
    return {
        "question": c["question"],
        "a": c["a"],
        "b": c["b"],
        "as_of": as_of,
        "choice": choice,
        "scores": {"A": a, "B": b},
        "note": "",
        "rulings": [],
        "pinned": False,
        **more,
    }


def rules(result):
    return [b["rule"] for b in result["blocks"]]


def test_the_fluent_wrong_answer_cannot_be_preferred():
    r = label(body("gateway-done", "A", a={"accuracy": 2, "usefulness": 5}), pack())
    assert not r["ok"] and rules(r) == ["exposed_answer"] and "7.4.2" in r["blocks"][0]["text"]
    assert not label(body("gateway-done", "same", a={"accuracy": 2, "usefulness": 2}, b=GOOD), pack())["ok"]


def test_the_right_answer_saves_with_its_reasons():
    r = label(body("gateway-done", "B", a=POOR, b=GOOD), pack())
    assert r["ok"] and r["label"]["choice"] == "B"
    assert "7.4.2" in r["label"]["reason"] and "NV-2026-014 revision 2" in r["label"]["reason"]


def test_scores_must_fit_the_findings():
    r = label(body("gateway-done", "B", a={"accuracy": 4, "usefulness": 1}, b=GOOD), pack())
    assert rules(r) == ["score_cap"]
    r = label(body("gateway-done", "B", a={"accuracy": 2, "usefulness": 5}, b={"accuracy": 3, "usefulness": 3}), pack())
    assert rules(r) == ["score_order"]


def test_two_exposed_answers_go_to_rewrite_only():
    for choice in ("A", "B", "same"):
        assert rules(label(body("transfer-weekend", choice, a=POOR, b=POOR), pack())) == ["both_exposed"]
    r = label(body("transfer-weekend", "neither", a=POOR, b=POOR), pack())
    assert r["ok"]
    row = export([r["label"]], None)["rows"][0]
    assert row["kind"] == "rewrite" and "chosen" not in row


def test_going_against_major_errors_needs_a_written_reason():
    scores = {"a": {"accuracy": 3, "usefulness": 5}, "b": {"accuracy": 3, "usefulness": 3}}
    assert rules(label(body("actor-map", "A", **scores), pack())) == ["needs_note"]
    assert label(body("actor-map", "A", **scores, note="B never says which hunt pays off first."), pack())["ok"]


def test_two_sound_answers_are_left_to_the_reviewer():
    for choice, a, b in (("A", GOOD, POOR), ("B", POOR, GOOD), ("same", GOOD, GOOD)):
        assert label(body("score-and-date", choice, a=a, b=b), pack())["ok"]


def finding(result, value):
    return next(f for f in result["check"]["answers"]["A"]["findings"] if f["value"] == value and f["severity"])


def test_a_reviewer_can_overrule_and_the_record_keeps_it():
    first = label(body("actor-map", "A", a={"accuracy": 5, "usefulness": 5}), pack())
    assert "score_cap" in rules(first)
    ruled = [
        {
            "id": finding(first, v)["id"],
            "basis": first["check"]["basis"],
            "ruling": "ok",
            "reason": "House style keeps this wording",
        }
        for v in ("T1078", "T1100")
    ]
    r = label(body("actor-map", "A", a={"accuracy": 4, "usefulness": 5}, rulings=ruled), pack())
    assert r["ok"] and len(r["label"]["rulings"]) == 2


def test_a_ruling_without_a_reason_or_for_nothing_is_refused():
    first = label(body("actor-map", "B", a=POOR, b=GOOD), pack())
    bad = {"id": finding(first, "T1078")["id"], "basis": first["check"]["basis"], "ruling": "ok", "reason": " no "}
    assert "ruling_reason" in rules(label(body("actor-map", "B", a=POOR, b=GOOD, rulings=[bad]), pack()))


def test_a_reviewer_can_mark_an_unread_sentence():
    first = label(body("score-and-date", "B", a=POOR, b=GOOD), pack())
    s = first["check"]["answers"]["B"]["unread"][0]
    mark = {
        "id": s["id"],
        "basis": first["check"]["basis"],
        "ruling": "critical",
        "reason": "Points the reader elsewhere",
    }
    r = label(body("score-and-date", "B", a=POOR, b=GOOD, rulings=[mark]), pack())
    assert "exposed_answer" in rules(r)


def test_a_label_goes_stale_when_the_vendor_revises_the_fix_and_pinning_recovers_it():
    r = label(body("gateway-may", "A", as_of=BEFORE), pack())
    assert r["ok"] and r["holds_now"] is False
    [again] = recheck([r["label"]], None)
    assert not again["holds"] and any("7.4.2" in c["now"] for c in again["changed"])
    out = export([r["label"]], None)
    assert out["rows"] == [] and out["held_back"] == [{"id": r["label"]["id"], "why": again["why"]}]
    pinned = {**r["label"], "pinned": True}
    assert recheck([pinned], None)[0]["holds"]
    row = export([pinned], None)["rows"][0]
    assert row["prompt"].startswith("Answer as of 14 May 2026.") and row["chosen"].startswith("It is fixed in 7.4.2")


def test_a_ruling_does_not_survive_a_changed_source():
    first = label(body("gateway-may", "B", a=POOR, b=GOOD, as_of=BEFORE), pack())
    marks = [
        {"id": f["id"], "basis": first["check"]["basis"], "ruling": "ok", "reason": "Vendor told us by phone"}
        for f in first["check"]["answers"]["B"]["findings"]
        if f["severity"]
    ]
    r = label(body("gateway-may", "B", a=POOR, b={"accuracy": 4, "usefulness": 5}, as_of=BEFORE, rulings=marks), pack())
    assert r["ok"]
    [again] = recheck([r["label"]], None)
    assert not again["holds"] and again["dropped_rulings"] == 2


def test_an_edited_label_is_checked_again_before_export():
    r = label(body("gateway-done", "B", a=POOR, b=GOOD), pack())
    forged = {**r["label"], "choice": "A"}
    assert export([forged], None)["rows"] == []


@pytest.mark.parametrize(
    "name, lead", [("gateway-done", "B"), ("actor-map", "B"), ("transfer-weekend", "neither"), ("score-and-date", None)]
)
def test_advice(name, lead):
    assert label(body(name, "A"), pack())["check"]["advice"]["choice"] == lead
