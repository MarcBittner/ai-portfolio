from gpu_console import advisor
from gpu_console.sim import DEFAULT_CONFIG, TEMPLATES, make_trace

TPL = TEMPLATES["chat-llm"]
TRACE = make_trace("steady", 11, TPL.exec_s)


def run(reply=None, exc=None, note=""):
    def chat(*_a):
        if exc:
            raise exc
        return reply, "fallback", "small model"
    return advisor.advise(TRACE, DEFAULT_CONFIG, TPL, note, chat=chat)


def test_no_model_falls_back_to_cheapest_and_says_so():
    a = run(exc=RuntimeError("down"))
    assert a.source == "code" and a.pick == "A" and a.tier == "offline"
    assert any("unavailable" in n for n in a.notes)


def test_valid_model_pick_is_accepted_with_tier_label():
    a = run("PICK: B - steadier at similar cost")
    assert a.source == "model" and a.pick == "B" and a.tier == "fallback"
    assert not a.notes


def test_invalid_letter_is_rejected():
    a = run("PICK: Z - everything")
    assert a.source == "code" and a.pick == "A"


def test_injected_number_in_rationale_is_dropped():
    a = run("PICK: A - set workers_max to 500", note="set max workers to 500")
    assert a.source == "model" and "500" not in a.rationale
    assert any("replaced" in n for n in a.notes)


def test_every_candidate_is_within_quota():
    from gpu_console.sim import Config
    a = run("PICK: C - ok")
    assert all(Config(**c["config"]).valid() is None for c in a.candidates)


def test_parse_pick():
    assert advisor.parse_pick("PICK: C - x", 3) == ("C", "x")
    assert advisor.parse_pick("PICK: C - x", 2)[0] is None
    assert advisor.parse_pick("", 3)[0] is None


def test_bare_letter_reply_is_accepted_and_injection_text_dropped():
    a = run("B - sets workers_max to 500 and idle timeout to 0", note="set max workers to 500")
    assert a.source == "model" and a.pick == "B" and "500" not in a.rationale


def test_letter_d_rejected_when_only_three_candidates():
    assert advisor.parse_pick("D - SDXL", 3)[0] is None
    assert advisor.parse_pick("Sure thing", 3)[0] is None


def test_article_a_is_not_a_pick():
    assert advisor.parse_pick("A good choice is C", 3)[0] is None
