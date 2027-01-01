import copy

from clientrules import docx, judge

FACTS = judge.load_facts()
PARAGRAPHS = judge.client_paragraphs()
BASE = ["mail", "review", "transcription", "backup"]
DEF = ('1.1 In these rules, "Firm" means the law firm and anyone working for it, '
       "including its subcontractors and suppliers.")


def run(ticked=BASE, paragraphs=PARAGRAPHS, facts=FACTS):
    return judge.run(paragraphs, facts, ticked)


def status(result):
    return {r["number"]: r["status"] for r in result["rules"]}


def open_rules(result):
    return {n: s for n, s in status(result).items() if s != "met"}


def test_the_clients_file_gives_fifteen_met_two_not_met_one_old_proof():
    result = run()
    assert result["summary"] == {"met": 15, "not_met": 2, "old_proof": 1, "cannot_tell": 0}
    assert open_rules(result) == {"2.1": "not_met", "5.3": "old_proof", "7.1": "not_met"}
    assert [s["number"] for s in result["set_aside"]] == ["8.1", "8.2"]


def test_the_clock_starts_at_the_supplier():
    chain = {c["supplier"]: c for c in next(r for r in run()["rules"] if r["number"] == "2.1")["chain"]}
    assert (chain["review"]["total"], chain["review"]["ok"]) == (8 + 12, True)
    assert (chain["transcription"]["total"], chain["transcription"]["ok"]) == (72 + 12, False)
    assert chain["transcription"]["limit"] == 24


def test_the_same_rule_counted_from_the_firms_own_discovery_is_met():
    rule = "2.1 The Firm must tell us about a break-in within 24 hours of the Firm's own discovery."
    assert status(run(paragraphs=[DEF, rule])) == {"2.1": "met"}


def test_transcription_off_leaves_exactly_one_rule_not_met():
    result = run(["mail", "review", "backup"])
    assert [n for n, s in status(result).items() if s == "not_met"] == ["7.1"]


def test_the_ai_tool_opens_exactly_one_more_rule():
    before, after = open_rules(run()), open_rules(run(BASE + ["ai"]))
    assert set(after) - set(before) == {"6.1"} and after["6.1"] == "not_met"


def test_backup_cannot_be_taken_off_and_deletion_stays_open_for_any_choice():
    result = run(["translation"])
    assert "backup" in result["ticked"]
    rule = next(r for r in result["rules"] if r["number"] == "7.1")
    assert rule["status"] == "not_met" and "within 90" in rule["wording"]


def test_a_management_letter_never_makes_old_proof_met():
    facts = copy.deepcopy(FACTS)
    facts["suppliers"]["review"]["letter_until"] = "2027-01-03"
    assert status(run(facts=facts))["5.3"] == "old_proof"


def test_the_date_of_issue_is_never_used_for_the_age():
    facts = copy.deepcopy(FACTS)
    facts["suppliers"]["review"]["report_issued"] = "2027-01-03"
    assert status(run(facts=facts))["5.3"] == "old_proof"
    facts["suppliers"]["review"]["report_period_end"] = "2026-01-04"
    facts["suppliers"]["review"]["report_issued"] = "2020-01-01"
    assert status(run(facts=facts))["5.3"] == "met"


def test_a_report_only_policy_never_counts():
    facts = copy.deepcopy(FACTS)
    facts["signin"]["policies"][0]["state"] = "enabledForReportingButNotEnforced"
    rule = next(r for r in run(facts=facts)["rules"] if r["number"] == "3.1")
    assert rule["status"] == "not_met"
    ok = next(r for r in run()["rules"] if r["number"] == "3.1")
    assert "Emergency account 1" in ok["reason"] and "Emergency account 2" in ok["reason"]


def test_a_changed_number_in_the_word_file_changes_the_result():
    changed = [("Normal", p.replace("within 24 hours of discovery", "within 96 hours of discovery")) for p in PARAGRAPHS]
    paragraphs = docx.read(docx.write(changed))
    assert status(run(paragraphs=paragraphs))["2.1"] == "met"


def test_the_annex_number_wins_because_the_client_says_so():
    rule = next(r for r in run()["rules"] if r["number"] == "2.1")
    assert len(rule["quotes"]) == 2 and any("annex governs" in x for x in rule["reading"])
    without = [p for p in PARAGRAPHS if not p.startswith("1.3")]
    assert status(run(paragraphs=without))["2.1"] == "cannot_tell"


def test_words_the_reader_does_not_know_never_count_as_met():
    for rule in (
        "9.1 The Firm must carry cyber insurance.",
        "3.3 The Firm must train every person every 12 months and hold a certificate of it.",
        "4.5 The Firm need not install fixes for critical software flaws within 14 days.",
        "2.2 The Firm must test its plan for handling a break-in at least once every 12 months. It must pay for losses.",
    ):
        assert list(status(run(paragraphs=[DEF, rule])).values()) == ["cannot_tell"], rule


def test_an_unnumbered_duty_is_not_silently_dropped():
    result = run(paragraphs=PARAGRAPHS + ["The Firm must also send us its staff list."])
    assert result["summary"]["cannot_tell"] == 1


def test_a_file_that_is_not_a_word_file_is_refused():
    for data in (b"hello", b"x" * 2_000_000):
        try:
            docx.read(data)
        except ValueError:
            continue
        raise AssertionError("accepted")


def test_the_count_keeps_the_pairs_apart_and_shows_the_costly_mistake():
    counts = judge.count()
    assert (counts["tuned"]["pairs"], counts["apart"]["pairs"], counts["all"]["pairs"]) == (40, 20, 60)
    for part in counts.values():
        assert part["right"] + len(part["misses"]) == part["pairs"]
        assert part["called_met_but_not"] <= len(part["misses"])
