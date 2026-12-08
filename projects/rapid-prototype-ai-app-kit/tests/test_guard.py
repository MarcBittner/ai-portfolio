from proto_kit.suggest import check_suggestion, deterministic_summary

BRIEF = "We target 50,000 devices and must ship in 12 weeks."


def test_valid_quote_accepted():
    assert check_suggestion("RISK: Fleet outgrows one table | QUOTE: We target 50,000 devices", BRIEF, [])["valid"]


def test_quote_case_and_punctuation_tolerated():
    assert check_suggestion('RISK: Fleet outgrows one table | QUOTE: "we target 50,000 devices."', BRIEF, [])["valid"]


def test_not_in_brief_rejected():
    assert not check_suggestion("RISK: Regulatory gap | QUOTE: the product is regulated by the FDA", BRIEF, [])["valid"]


def test_duplicate_title_rejected():
    assert not check_suggestion("RISK: Fleet outgrows | QUOTE: We target 50,000 devices", BRIEF, ["fleet outgrows"])["valid"]


def test_wrong_format_rejected():
    assert not check_suggestion("Here is a thought.", BRIEF, [])["valid"]


def test_deterministic_summary_states_numbers():
    s = deterministic_summary("Acme (x)", [{"severity": "high"}, {"severity": "low"}],
                              {"fits": True, "effort_after_cuts": 10, "capacity_eng_weeks": 14, "weeks": 8})
    assert s.startswith("2 risks, 1 high.") and "10 engineer-weeks" in s
