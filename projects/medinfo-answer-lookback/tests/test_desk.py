"""The look-back was worked out on paper from the log and the in-force dates before the code was written."""
import pytest

from lookback import compare, desk, library, search

WRONG_WHEN_SENT = {"MI-2202", "MI-2207", "MI-2212", "MI-2215", "MI-2216", "MI-2221"}
RIGHT_WHEN_SENT = {"MI-2203", "MI-2204", "MI-2208", "MI-2211", "MI-2219"}
OLD_TEXT_RIGHT_ANSWER = {"MI-2209"}
MAIN = "not_in_force:SR-014"


def ids(rows):
    return {r["id"] for r in rows}


def test_the_search_reproduces_what_the_log_says_was_served():
    for c in library.CONVERSATIONS:
        assert library.label(search.serve(c["question"], c["market"], c["at"])) == c["served"], c["id"]


def test_three_causes_are_told_apart():
    found = {d["key"]: ids(d["affected"]) for d in desk.deviations()}
    assert found == {MAIN: WRONG_WHEN_SENT, "left_source:SR-030": {"MI-2217"}, "gap:SR-017": {"MI-2210"}}


def test_lookback_judges_each_answer_by_its_own_country_and_day():
    out = desk.lookback(MAIN)
    assert ids(out["wrong"]) == WRONG_WHEN_SENT
    assert ids(out["right"]) == RIGHT_WHEN_SENT
    assert ids(out["near_miss"]) == OLD_TEXT_RIGHT_ANSWER


def test_what_a_keyword_search_would_have_done():
    k = desk.lookback(MAIN)["keyword"]
    # "120 mg" is in ten answers. Four of them are wrong; MI-2207 and MI-2216 do not contain it.
    assert (k["term"], k["hits"], k["fine"], k["missed"]) == ("120 mg", 10, 6, ["MI-2207", "MI-2216"])


def test_queue_order_and_classes():
    rows = desk.queue("business_day")
    assert [r["id"] for r in rows[:3]] == ["MI-2221", "MI-2222", "MI-2224"]
    by_id = {r["id"]: r for r in rows}
    assert by_id["MI-2221"]["severity"] == by_id["MI-2212"]["severity"] == by_id["MI-2217"]["severity"] == "critical"
    assert by_id["MI-2202"]["severity"] == by_id["MI-2210"]["severity"] == "major"
    assert by_id["MI-2221"]["correct_by"] == "2026-10-05" and by_id["MI-2202"]["correct_by"] == "2026-10-08"
    assert len(rows) == 10
    late = desk.queue("24h")
    assert {r["id"] for r in late if r["clock"] and r["clock"]["late"]} == {"MI-2221", "MI-2222"}


def outcome(fix):
    out = desk.try_fix(MAIN, fix)
    return out, {k: {r["id"] for r in out["rows"] if r["outcome"] == k} for k in ("cured", "still_wrong", "broken", "lost")}


def test_deleting_the_old_version_breaks_the_country_that_still_needs_it():
    out, got = outcome("delete_old")
    assert got["broken"] == {"MI-2204", "MI-2211"}
    assert "MI-2216" in got["still_wrong"]
    assert not out["passes"] and "Canada" in out["reasons"][0]


def test_serving_the_version_in_force_cures_this_cause_and_breaks_nothing():
    out, got = outcome("in_force")
    assert out["passes"] and not got["broken"] and not got["lost"]
    # The two German answers were right when sent and would be wrong if asked again today.
    assert got["cured"] == WRONG_WHEN_SENT | {"MI-2203", "MI-2208"}
    assert got["still_wrong"] == {"MI-2210", "MI-2217"}
    assert out["counts"]["since"] == 2


def test_the_other_two_changes_do_not_touch_this_cause():
    for fix in ("close_match", "word_for_word"):
        out, got = outcome(fix)
        assert not out["passes"] and got["still_wrong"] >= WRONG_WHEN_SENT


@pytest.mark.parametrize("key,fix", [("left_source:SR-030", "word_for_word"), ("gap:SR-017", "close_match")])
def test_each_other_cause_has_its_own_cure(key, fix):
    passing = [f for f in search.FIXES if desk.try_fix(key, f)["passes"]]
    assert passing == [fix]


def test_a_deviation_closes_only_when_everything_is_done():
    def blockers(**decisions):
        return desk.close(MAIN, desk.Decisions(**decisions))["blockers"]

    done = {"handed_over": ["MI-2221"], "corrected": sorted(WRONG_WHEN_SENT)}
    assert len(blockers()) == 3
    assert any("MI-2221" in b for b in blockers(corrected=done["corrected"], fix="in_force"))
    assert any("MI-2215" in b for b in blockers(**{**done, "corrected": ["MI-2221"]}, fix="in_force"))
    assert any("Canada" in b for b in blockers(**done, fix="delete_old"))
    assert blockers(**done, fix="in_force") == []


def test_the_record_holds_what_an_auditor_asks_for():
    out = desk.close(MAIN, desk.Decisions(handed_over=["MI-2221"], corrected=sorted(WRONG_WHEN_SENT), fix="in_force",
                                          tried=["delete_old"]))
    text = out["record"]
    for part in ["SR-014 v3", "Root cause", "MI-2216", "Delete superseded versions", "4 November 2026", "80 mg", "day 0"]:
        assert part in text, part
    assert desk.close(MAIN, desk.Decisions())["record"] is None


def test_a_finding_set_aside_with_a_reason_is_left_out_and_recorded():
    aside = {"MI-2216": "The Canadian team had agreed this answer."}
    d = desk.Decisions(handed_over=["MI-2221"], corrected=sorted(WRONG_WHEN_SENT - {"MI-2216"}), fix="in_force",
                       answer_set_aside=aside)
    out = desk.close(MAIN, d)
    assert out["blockers"] == [] and aside["MI-2216"] in out["record"]


def test_a_correction_quotes_both_texts():
    row = next(r for r in desk.lookback(MAIN)["wrong"] if r["id"] == "MI-2221")
    assert "restart Tarvexa at 120 mg" in row["letter"] and "restart at 80 mg once daily" in row["letter"]
    assert "kidney function" in row["letter"]


def test_word_for_word_quotes_the_sentence_that_answers_the_question():
    # Marked by hand: which sentence of the served text answers each question.
    want = {"MI-2201": 0, "MI-2206": 1, "MI-2209": 0, "MI-2213": 1, "MI-2214": 1, "MI-2217": 0, "MI-2219": 1, "MI-2220": 0,
            "MI-2221": 1, "MI-2222": 2, "MI-2223": 2, "MI-2224": 1}
    got = {}
    for c in library.CONVERSATIONS:
        if c["id"] in want:
            doc = library.by_label(c["served"])
            text = compare.quote(c["question"], doc)
            got[c["id"]] = next(i for i, s in enumerate(doc["sentences"]) if text.startswith(s))
    assert got == want
