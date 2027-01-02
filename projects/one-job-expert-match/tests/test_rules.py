"""The three choices, each trap by name, months, quotes and the invitation."""
from onejob import engine, invite
from onejob.corpus import corpus
from onejob.months import months_of, union_months


def req(result, number):
    return next(r for r in result["requirements"] if r["number"] == number)


def found(r):
    return {p["id"] for p in r["all_experts"]}


def run(sol="s1", amendment=0):
    return engine.run(sol, amendment)


def test_as_issued_one_gap():
    r = run()
    assert r["headline"] == "4 of 5 requirements covered. Nobody has done number 2."
    assert found(req(r, 2)) == set()
    assert r["looked_through"] == 210


def test_amendment_1_closes_the_gap():
    r = run(amendment=1)
    assert r["headline"] == "5 of 5 requirements covered."
    assert found(req(r, 2)) == {"p09"}
    changed = req(r, 2)["changed"]
    assert "moderate or high" in changed["new"] and "moderate or high" not in changed["old"]


def test_amendment_2_drops_the_first_expert():
    first = req(run(), 1)["experts"][0]["id"]
    r = run(amendment=2)
    assert first not in found(req(r, 1))
    assert r["headline"] == "3 of 5 requirements covered. Nobody has done numbers 1 and 2."


def test_untouched_requirements_stay():
    base = run()
    for amendment, touched in ((1, 2), (2, 1)):
        other = run(amendment=amendment)
        for number in {1, 2, 3, 4, 5} - {touched}:
            assert req(other, number) == req(base, number)


def test_nearest_two_and_what_each_lacks():
    near = req(run(), 2)["nearest"]
    assert [n["id"] for n in near] == ["p08", "p09"]
    assert near[0]["lacks"] == "took a system through a high-impact approval, but for a defense agency"
    assert near[1]["lacks"] == "did it for a health agency, but at moderate impact"


def test_trap_all_words_but_in_two_jobs():
    assert "p08" not in found(req(run(), 2))
    assert "p08" not in found(req(run("s5"), 1))


def test_trap_approval_never_given():
    assert "p10" not in found(req(run(), 2))
    assert "p10" not in found(req(run("s5"), 1))


def test_trap_supported_not_led():
    assert "p11" not in found(req(run(), 2))
    assert "p05" not in found(req(run(), 1))
    assert "p40" not in found(req(run("s6"), 2))


def test_trap_two_jobs_at_once_count_once():
    assert union_months([months_of("2019-01", "2021-12"), months_of("2020-01", "2022-12")]) == 48
    assert "p21" not in found(req(run(), 3))
    assert "p20" in found(req(run(), 3))
    assert "p21" in found(req(run("s6"), 1))


def test_month_ends_count_both():
    assert union_months([months_of("2017-03", "2022-02")]) == 60
    assert union_months([months_of("2026-12", "present")]) == 2
    assert "p23" in found(req(run(), 3))


def test_trap_one_month_too_old_and_the_month_of_the_limit():
    assert "p03" not in found(req(run(), 1))
    assert "p07" in found(req(run(), 1))
    assert "p39" not in found(req(run("s6"), 2))


def test_trap_office_renamed_or_only_the_parent_named():
    assert "p30" in found(req(run(), 4))
    assert "p30" in found(req(run("s7"), 1))
    assert "p09" in found(req(run(amendment=1), 2))
    assert "p54" in found(req(run("s7"), 3))


def test_trap_abbreviation_used_for_something_else():
    assert "p12" not in found(req(run(), 2))
    assert "p12" not in found(req(run("s5"), 1))


def test_trap_narrower_counts_broader_does_not():
    assert "p02" in found(req(run(), 1))
    assert "p04" not in found(req(run(), 1))
    assert "p32" in found(req(run(), 5))
    assert "p34" not in found(req(run(), 5))


def test_trap_lost_bid():
    assert "p29" not in found(req(run(), 4))
    assert "p29" not in found(req(run("s7"), 1))


def test_trap_true_match_in_other_words():
    assert "p06" in found(req(run(), 1))
    assert "p06" in found(req(run("s5"), 2))


def test_trap_number_below_the_asked_one():
    assert "p22" not in found(req(run(), 3))
    assert "p44" not in found(req(run("s7"), 2))


def test_trap_helped_to_write_this_solicitation():
    r = req(run(), 1)
    assert "p37" not in found(r)
    assert [h["id"] for h in r["held"]] == ["p37"]
    assert [h["id"] for h in req(run("s6"), 2)["held"]] == ["p58"]


def test_first_half_matches_the_right_answers(truth):
    for sol in ("s1", "s2", "s3", "s4"):
        result = run(sol)
        for number, answer in truth[sol].items():
            r = req(result, int(number))
            assert found(r) == set(answer["people"]), (sol, number)
            assert {h["id"] for h in r["held"]} == set(answer.get("held", [])), (sol, number)


def test_every_quote_stands_letter_by_letter():
    c = corpus()
    for sol in c.solicitations:
        for amendment in (0, 1, 2) if sol == "s1" else (0,):
            text = c.text(sol, amendment)
            for r in c.requirements(sol, amendment):
                start, end = r["span"]
                assert text[start:end] == r["quote"]
    for job_id, facts in c.facts.items():
        for f in facts:
            start, end = f["span"]
            assert c.jobs[job_id]["text"][start:end] == f["quote"]


def test_a_made_up_quote_is_thrown_out():
    from onejob.corpus import place

    assert place("I led the move.", "I led the move.") == (0, 15)
    assert place("I led the move.", "I led the whole move.") is None
    assert place("I led the move.", "") is None


def test_the_shall_list_is_complete():
    c = corpus()
    for sol in c.solicitations:
        assert c.unaccounted(sol) == [], sol


def test_invitation_names_no_bidder_agency_or_number():
    for amendment in (0, 1):
        for r in run(amendment=amendment)["requirements"]:
            for p in r["experts"]:
                text = invite.draft("s1", amendment, r["number"], p["id"])
                assert "Please share nothing that is not public." in text
                for banned in ("Wellness", "WBA", "27-R", "solicitation", "bid", "Benefits Records System"):
                    assert banned.lower() not in text.lower(), (banned, text)


def test_same_press_same_answer():
    assert run() == run()
