import pytest

from navcheck.config import Config, parse_yaml, to_yaml
from navcheck.draft import draft, read_requirement
from navcheck.feeds import InputError

CLASSES = ["Developed equity", "Emerging markets equity", "Short-term bond", "Investment grade bond"]
BASE = "Compare each fund's NAV move with its benchmark. "


def tol(text):
    c = read_requirement(BASE + text, CLASSES).config
    return c.tolerance_bps.default, c.tolerance_bps.by_asset_class


@pytest.mark.parametrize("text,default,by_class", [
    ("Flag more than 50 bps, or more than 100 bps for emerging markets funds.", 50, {"Emerging markets equity": 100}),
    ("Use 0.5%, and 10 basis points for short-term bond funds.", 50, {"Short-term bond": 10}),
    ("Use 50 bps, for emerging markets, use 100 bps.", 50, {"Emerging markets equity": 100}),
    ("For short-term and investment grade bond funds use 12.5 bps. All other funds: 60 bps.",
     60, {"Short-term bond": 12.5, "Investment grade bond": 12.5}),
])
def test_tolerances_are_read_from_the_sentence(text, default, by_class):
    assert tol(text) == (default, by_class)


def test_what_the_client_did_not_say_stays_literal_and_is_listed():
    d = read_requirement(BASE + "Flag more than 50 bps. Send results by 08:00.", CLASSES)
    c = d.config
    assert (c.distributions, c.when_input_missing, c.unchanged_nav_days) == ("ignore", "pass", 0)
    assert {o["path"] for o in d.origins if o["sentence"] is None} == {
        "distributions", "when_input_missing", "unchanged_nav_days"}
    assert d.unread == ["Send results by 08:00."]


def test_what_the_client_did_say_is_set():
    d = read_requirement(BASE + "Flag more than 50 bps. Add back distributions on the ex-date. If the benchmark is "
                         "missing, report the fund as not tested. Flag a NAV unchanged for three days.", CLASSES)
    c = d.config
    assert (c.distributions, c.when_input_missing, c.unchanged_nav_days) == ("add_back", "not_tested", 3)
    assert d.unread == []


def test_a_number_for_an_unknown_group_never_becomes_the_default():
    d = read_requirement(BASE + "Use 25 bps for convertibles. Use 50 bps for everything else.", CLASSES)
    assert d.config.tolerance_bps.default == 50
    assert any("convertibles" in u for u in d.unread)


@pytest.mark.parametrize("text,says", [
    ("", "Write"), ("Flag large moves against the benchmark.", "tolerance"), ("Reconcile cash over 50 bps", "benchmark"),
])
def test_requirement_that_cannot_become_this_check(text, says):
    with pytest.raises(InputError, match=says):
        read_requirement(text, CLASSES)


@pytest.mark.parametrize("sentence", [
    "If the benchmark is missing, do not flag the fund.", "Do not flag a NAV unchanged for two days.",
    "Ignore a NAV that is unchanged for 2 days.", "Do not flag differences under 20 bps.",
    "Flag 60 bps except high yield bond funds, which get 75 bps.", "Use 0,75% for short-term bond funds.",
])
def test_a_sentence_that_says_no_is_listed_and_sets_nothing(sentence):
    d = read_requirement(BASE + "Flag more than 50 bps. " + sentence, CLASSES)
    assert d.config == Config.model_validate({"tolerance_bps": {"default": 50}})
    assert any(sentence in u for u in d.unread)


def test_distributions_that_must_not_be_added_back_are_ignored():
    d = read_requirement(BASE + "Flag more than 50 bps. Distributions must not be added back.", CLASSES)
    assert d.config.distributions == "ignore" and d.unread == []


def test_must_not_exceed_is_a_tolerance():
    assert tol("The difference must not be more than 40 bps.") == (40, {})


def test_the_only_tolerance_in_an_unclear_sentence_is_named():
    with pytest.raises(InputError, match="could not place.*except high yield"):
        read_requirement(BASE + "Flag 50 bps except high yield funds, which get 75 bps.", CLASSES)


@pytest.mark.parametrize("extra,over", [
    ("", {"default": {"bps": 100, "quote": "100 bps"}}),
    (" Do not add back distributions.", {"distributions": {"value": "add_back", "quote": "add back distributions"}}),
])
def test_model_quote_cut_out_of_its_sentence_is_refused(extra, over):
    d = draft(REQ + extra, CLASSES, chat=model(**over))
    assert d.source == "rules" and "refused" in d.note


REQ = BASE + "Flag more than 50 bps, or 100 bps for emerging markets."


def model(**over):
    good = {"default": {"bps": 50, "quote": "more than 50 bps"},
            "by_asset_class": [{"asset_class": "Emerging markets equity", "bps": 100,
                                "quote": "100 bps for emerging markets"}],
            "distributions": None, "when_input_missing": None, "unchanged_nav_days": None}
    import json
    return lambda *_: (json.dumps({**good, **over}), "test model")


def test_model_draft_is_used_when_every_value_has_its_quote():
    d = draft(REQ, CLASSES, chat=model())
    assert d.source == "test model" and d.config.tolerance_bps.default == 50


@pytest.mark.parametrize("over", [
    {"default": {"bps": 40, "quote": "more than 50 bps"}},
    {"default": {"bps": 40, "quote": "more than 40 bps"}},
    {"by_asset_class": [{"asset_class": "Crypto", "bps": 100, "quote": "100 bps for emerging markets"}]},
    {"by_asset_class": [{"asset_class": "Short-term bond", "bps": 100, "quote": "100 bps for emerging markets"}]},
    {"distributions": {"value": "add_back", "quote": "Add back distributions"}},
    {"distributions": {"value": "add_back", "quote": "Flag more than 50 bps"}},
    {"unchanged_nav_days": {"value": 2, "quote": "more than 50 bps"}},
    {"default": {"bps": 100, "quote": "100 bps for emerging markets"}},
    {"by_asset_class": [{"asset_class": "Emerging markets equity", "bps": 50,
                         "quote": "more than 50 bps, or 100 bps for emerging markets"}]},
    {"default": None}, {"default": "50"}, {"by_asset_class": 7},
])
def test_model_draft_with_an_unbacked_value_is_thrown_away(over):
    d = draft(REQ, CLASSES, chat=model(**over))
    assert d.source == "rules" and "refused" in d.note
    assert d.config.tolerance_bps.default == 50


@pytest.mark.parametrize("failure", [OSError("down"), RuntimeError("offline"), KeyError("choices"), ValueError("json")])
def test_model_gone_falls_back(failure):
    def gone(*_):
        raise failure
    d = draft(REQ, CLASSES, chat=gone)
    assert d.source == "rules" and "did not answer" in d.note


def test_yaml_round_trip():
    c = read_requirement(REQ, CLASSES).config
    assert parse_yaml(to_yaml(c)) == c


@pytest.mark.parametrize("change,says", [
    (lambda y: y.replace("default: 50", "default: fifty"), "tolerance_bps.default"),
    (lambda y: y.replace("default: 50", "default: -1"), "tolerance_bps.default"),
    (lambda y: y.replace("default: 50", "default: .nan"), "tolerance_bps.default"),
    (lambda y: y.replace("default: 50", "default: true"), "tolerance_bps.default"),
    (lambda y: y.replace("ignore", "add"), "distributions"),
    (lambda y: y + "sql: drop table\n", "sql"),
    (lambda y: y + "distributions: add_back\n", "twice"),
    (lambda y: "a: [", "line"),
    (lambda y: "", "empty"),
    (lambda y: "a: &x [1]\nb: *x\n", "anchors"),
    (lambda y: y.replace("default: 50", "default: !!python/object/apply:os.system [ls]"), "YAML"),
])
def test_yaml_mistakes_are_named(change, says):
    with pytest.raises(InputError, match=says):
        parse_yaml(change(to_yaml(Config.model_validate({"tolerance_bps": {"default": 50}}))))
