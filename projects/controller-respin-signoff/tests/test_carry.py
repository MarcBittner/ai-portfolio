from respin.carry import Judge, untested
from respin.files import load


def states(files, candidate=None):
    return {(c.case, c.config): c for c in Judge(load(files), candidate).cells()}


T = "t: {area: app, minutes: 30, covers: [%s], runs_on: [%s]}\n"


def test_a_change_deep_below_the_test_voids_the_pass(small):
    c = states(small(T % ("screen", "k-v"), "t,k-v,RC1,passed\n"))["t", "k-v"]
    assert c.state == "again" and c.tracker == "passed"
    assert "covers screen, which uses link, which uses radio" in c.why


def test_a_change_elsewhere_leaves_the_pass_alone(small):
    assert states(small(T % ("disk", "k-v"), "t,k-v,RC1,passed\n"))["t", "k-v"].state == "counts"


def test_a_part_that_only_one_controller_has_voids_only_that_controller(small):
    cells = states(small(T % ("both", "k-v, k2-v"), "t,k-v,RC1,passed\nt,k2-v,RC1,passed\n", builds="{RC2: [b], RC1: []}"))
    assert cells["t", "k-v"].state == "counts" and cells["t", "k2-v"].state == "again"


def test_a_change_taken_out_voids_what_was_run_with_it(small):
    # RC3 is RC2 without a. The pass on RC2 had a, the pass on RC1 did not.
    b = "{RC3: [], RC2: [a], RC1: []}"
    assert states(small(T % ("radio", "k-v"), "t,k-v,RC2,passed\n", builds=b))["t", "k-v"].state == "again"
    c = states(small(T % ("radio", "k-v"), "t,k-v,RC1,passed\nt,k-v,RC2,failed\n", builds=b))["t", "k-v"]
    assert (c.state, c.build, c.tracker) == ("counts", "RC1", "failed")


def test_a_check_of_the_build_itself_never_moves(small):
    case = "t: {area: update, minutes: 30, covers: [disk], runs_on: [k-v], every_build: true}\n"
    assert states(small(case, "t,k-v,RC1,passed\n"))["t", "k-v"].state == "again"
    assert states(small(case, "t,k-v,RC2,passed\n"))["t", "k-v"].state == "counts"


def test_a_failure_stays_until_something_it_uses_changes(small):
    assert states(small(T % ("disk", "k-v"), "t,k-v,RC1,failed\n"))["t", "k-v"].state == "failed"
    assert states(small(T % ("radio", "k-v"), "t,k-v,RC1,failed\n"))["t", "k-v"].state == "again"


def test_the_newest_result_wins_and_no_result_is_never_run(small):
    f = small(T % ("disk", "k-v, k2-v"), "t,k-v,RC2,failed\nt,k-v,RC2,passed\n")
    assert states(f)["t", "k-v"].state == "counts" and states(f)["t", "k2-v"].state == "missing"


def test_a_fix_has_to_be_proven_even_when_the_files_miss_the_link(small):
    f = small(T % ("disk", "k-v"), "t,k-v,RC1,passed\n", "M-1,Bug,t,k-v,safety,a,,0,\n")
    assert states(f)["t", "k-v"].state == "again"


def test_a_change_no_test_reaches_is_named(small):
    assert untested(load(small(T % ("disk", "k-v")))) == ["a"]
    assert untested(load(small(T % ("screen", "k-v")))) == []


def test_the_sample_loses_61_of_67(files):
    got = [c.state for c in Judge(load(files)).cells()]
    assert (got.count("counts"), got.count("again"), len(got)) == (6, 61, 67)


def test_a_pass_from_rc2_was_already_out_of_date_on_rc3(files):
    c = states(files)["sign-in", "ios18-kite"]
    assert c.build == "RC2" and c.state == "again" and "ch-224" in c.why
