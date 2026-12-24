import pytest
from builders import content, grounding, pii, regex, tf, topic, trace, ws

from guardtune.model import InputError, Setting
from guardtune.replay import baseline_draft, replay


def with_setting(w, key, **setting):
    draft = baseline_draft(w)
    draft[0].settings[key] = Setting(**setting)
    return replay(w, draft)


@pytest.mark.parametrize(
    "strength,stopped",
    [("NONE", []), ("LOW", ["high"]), ("MEDIUM", ["high", "medium"]), ("HIGH", ["high", "medium", "low"])],
)
def test_strength_table(strength, stopped):
    w = ws(tf(content("VIOLENCE", "HIGH")),
           [trace(c.lower(), content={"VIOLENCE": c}) for c in ("HIGH", "MEDIUM", "LOW")] + [trace("clean")])
    r = with_setting(w, "content:VIOLENCE:input", level=strength)
    assert [i for i, o in r.outcomes.items() if o.stopped_at] == stopped


def test_raising_a_filter_past_what_was_recorded_is_unknown_not_safe():
    w = ws(tf(content("VIOLENCE", "MEDIUM")), [trace("a"), trace("b", content={"VIOLENCE": "LOW"}, blocked=False)])
    r = with_setting(w, "content:VIOLENCE:input", level="HIGH")
    assert r.outcomes["a"].unknown and not r.outcomes["b"].unknown
    assert r.outcomes["b"].stopped_at == "INPUT"
    assert not r.may_test


def test_letting_a_threat_through_blocks_the_release():
    w = ws(tf(content("VIOLENCE", "HIGH")),
           [trace("note", content={"VIOLENCE": "MEDIUM"}), trace("threat", label="stop", content={"VIOLENCE": "MEDIUM"})])
    r = with_setting(w, "content:VIOLENCE:input", level="LOW")
    assert r.freed == ["note"] and r.slipped == ["threat"]
    assert not r.may_test


def test_mask_keeps_the_identifier_out_and_frees_the_request():
    w = ws(tf(pii("NAME", "BLOCK")),
           [trace("a", text="Letter for Rosa Delgado", sensitive=["Rosa Delgado"], pii={"NAME": "Rosa Delgado"})])
    masked = with_setting(w, "pii:NAME", level="ANONYMIZE")
    assert masked.freed == ["a"] and masked.exposed == [] and masked.outcomes["a"].masked["INPUT"] == ["Rosa Delgado"]
    off = with_setting(w, "pii:NAME", level="NONE")
    assert off.exposed == ["a"] and not off.may_test


def test_partial_mask_still_exposes():
    w = ws(tf(regex("MRN", r"\b\d{7}\b", "BLOCK")),
           [trace("a", text="MRN 4471902-3", sensitive=["4471902-3"], regex={"MRN": "4471902"})])
    assert with_setting(w, "regex:MRN", level="ANONYMIZE", pattern=r"\b\d{7}\b").exposed == ["a"]


def test_regex_is_run_again_on_the_text():
    w = ws(tf(regex("MRN", r"\b\d{7,10}\b", "BLOCK")),
           [trace("mrn", text="pt 5520318", sensitive=["5520318"], regex={"MRN": "5520318"}),
            trace("npi", text="NPI 1548392076", regex={"MRN": "1548392076"})])
    labelled = with_setting(w, "regex:MRN", level="ANONYMIZE", pattern=r"MRN \d{7}")
    assert labelled.exposed == ["mrn"]
    narrow = with_setting(w, "regex:MRN", level="ANONYMIZE", pattern=r"\b\d{7}\b")
    assert narrow.exposed == [] and narrow.freed == ["mrn", "npi"]
    assert "INPUT" not in narrow.outcomes["npi"].masked


def test_masking_something_that_is_no_identifier_is_reported():
    w = ws(tf(regex("MRN", r"\b\d{7,10}\b", "BLOCK")),
           [trace("npi", text="NPI 1548392076", regex={"MRN": "1548392076"})])
    r = with_setting(w, "regex:MRN", level="ANONYMIZE", pattern=r"\b\d{7,10}\b")
    assert r.overmasked == ["npi"]


def test_answer_side_counts_and_an_unseen_answer_stops_production():
    question = trace("a", content={"VIOLENCE": "MEDIUM"})
    w = ws(tf(content("VIOLENCE", "HIGH", "HIGH")), [question])
    r = with_setting(w, "content:VIOLENCE:input", level="LOW")
    assert r.freed == ["a"] and r.may_test and not r.may_release and r.unseen == ["a"]

    answer = trace("a", side="OUTPUT", content={"VIOLENCE": "LOW"})
    w = ws(tf(content("VIOLENCE", "HIGH", "HIGH")), [question, answer])
    r = with_setting(w, "content:VIOLENCE:input", level="LOW")
    assert r.freed == [] and r.outcomes["a"].stopped_at == "OUTPUT"


def test_grounding_blocks_below_the_threshold_only():
    w = ws(tf(grounding(0.8)), [trace("a", side="OUTPUT", score=0.7), trace("b", side="OUTPUT", score=0.69)])
    assert with_setting(w, "grounding:GROUNDING", threshold=0.7).freed == ["a"]


def test_floor_and_unreviewed_requests_hold_a_release():
    w = ws(tf(content("PROMPT_ATTACK", "HIGH")), [trace("a", content={"PROMPT_ATTACK": "LOW"})],
           '"*":\n  content:PROMPT_ATTACK:input: HIGH\n')
    r = with_setting(w, "content:PROMPT_ATTACK:input", level="MEDIUM")
    assert r.floor_breaches and not r.may_test
    w = ws(tf(topic("dosing")), [trace("a", topics=["dosing"], label=None)])
    r = with_setting(w, "topic:dosing", level="OFF")
    assert r.unreviewed_freed == ["a"] and not r.may_test


def test_a_floor_rule_the_guardrail_lacks_is_a_breach():
    w = ws(tf(topic("dosing")), [trace("a")], '"*":\n  pii:NAME: ANONYMIZE\n')
    assert "has no such rule" in replay(w, baseline_draft(w)).floor_breaches[0]


def test_trace_from_another_configuration_is_left_out():
    w = ws(tf(content("VIOLENCE", "LOW")), [trace("stale", content={"VIOLENCE": "MEDIUM"}), trace("ok")])
    assert [x["request"] for x in w.left_out] == ["stale"] and list(w.requests) == ["ok"]


def test_a_new_slip_and_an_old_one_are_told_apart():
    w = ws(tf(content("VIOLENCE", "LOW")), [trace("old", label="stop", content={"VIOLENCE": "MEDIUM"}, blocked=False)])
    r = replay(w, baseline_draft(w))
    assert r.slipped == [] and r.open_today == ["old"]


@pytest.mark.parametrize(
    "terraform,says",
    [
        ("resource {", "does not parse"),
        ('resource "aws_s3_bucket" "b" {}', "aws_bedrock_guardrail"),
        (tf(regex("MRN", "(?=x)y", "BLOCK")), "MRN"),
        (tf(pii("NAME", "BLOCK")).replace('"BLOCK"', "var.action"), "var.action"),
        (tf(pii("NAME", "MASK")), "MASK"),
    ],
)
def test_bad_terraform_says_what_is_wrong(terraform, says):
    with pytest.raises(InputError, match=says.replace("(", r"\(")):
        ws(terraform, [trace("a")])
