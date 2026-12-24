"""Each calculation against a value worked out by hand or taken from the standard tables."""
import pytest

from itemdesk import calc


def right(stem, read=""):
    return [round(r.value, 4) for r in calc.work(stem, read).right]


@pytest.mark.parametrize(("stem", "want"), [
    # 36 / (1200 * 5) = 0.006
    ("An auditor finds 36 errors in 1,200 invoices, each with 5 fields. What is the DPMO?", [6000]),
    # 3.4 DPMO is six sigma with the shift and 4.5 without it
    ("A process has 3.4 DPMO. What is its sigma level with the 1.5 sigma shift?", [5.9999]),
    ("A process has 3.4 DPMO. Without a shift, what is its sigma level?", [4.4999]),
    ("A process has 3.4 DPMO. What is its sigma level?", [5.9999, 4.4999]),
    # 0.95 * 0.9 * 0.98
    ("Three steps have yields of 95%, 90% and 98%. What is the rolled throughput yield?", [0.8379]),
    ("Of 500 orders, 40 were reworked and 10 were scrapped. What is the first-pass yield?", [0.9]),
    ("Of 500 orders, 40 were reworked and 10 were scrapped. What is the yield?", [0.9, 0.98]),
    # (10.6 - 10.1) / 0.3 and 1.2 / 0.6
    ("LSL is 9.4, USL is 10.6, the mean is 10.1 and the standard deviation is 0.1. What is Cpk?", [1.6667]),
    ("LSL is 9.4, USL is 10.6, the mean is 10.1 and the standard deviation is 0.1. What is Cp?", [2.0]),
    ("A part must be 10 ± 0.6 mm; mean 10.1, standard deviation 0.1. What is Cpk?", [1.6667]),
    # 50 + 0.577 * 4 and 50 - 0.577 * 4
    ("Subgroups of 5, grand mean 50, average range 4. What is the upper control limit?", [52.308]),
    ("Subgroups of 5, grand mean 50, average range 4. What is the lower control limit?", [47.692]),
    # squares 16 + 4 + 0 + 4 + 16 = 40; 40/4 = 10, 40/5 = 8
    ("A sample gave 4, 6, 8, 10 and 12. What is the standard deviation?", [3.1623]),
    ("The whole population is 4, 6, 8, 10 and 12. What is the standard deviation?", [2.8284]),
    ("The values are 4, 6, 8, 10 and 12. What is the standard deviation?", [3.1623, 2.8284]),
    # (480 - 30) / 150
    ("An 8-hour shift has two 15-minute breaks. Customers order 150 units. What is the takt time?", [3.0]),
    ("There are 18 minutes of value-added work in a lead time of 6 hours. What is the process cycle efficiency?", [0.05]),
    ("There are 240 claims in progress, and the team completes 40 a day. How long does a claim take?", [6.0]),
    ("Availability 90%, performance 95%, quality 98%. What is the OEE?", [0.8379]),
    # (1.96 * 12 / 3) ** 2 = 61.4656
    ("Standard deviation of 12 minutes, within 3 minutes at 95% confidence. What sample size is needed?", [62]),
    ("Severity 8, occurrence 3 and detection 5. What is the risk priority number?", [120]),
    # 30 * 1440 * 0.001; 28 days; 365/12 days; 31 days
    ("The target is 99.9% a month. How large is the error budget in minutes?", [43.2, 40.32, 43.8, 44.64]),
    ("The target is 99.9% over 30 days. How large is the error budget in minutes?", [43.2]),
    ("There were 80 deployments, and 12 of them led to a rollback. What is the change failure rate?", [0.15]),
    ("Changes took 2, 30, 4, 3 and 6 hours. What is the median lead time for changes?", [4]),
    ("Changes took 2, 30, 4, 3 and 6 hours. What is the lead time for changes?", [4, 9]),
])
def test_worked_by_hand(stem, want):
    assert right(stem) == want


@pytest.mark.parametrize("kind", ["sigma", "yield", "capability", "spread", "budget", "middle"])
def test_the_sentence_a_repair_adds_leaves_one_reading(kind):
    stem = {"sigma": "A process has 6,210 DPMO. What is its sigma level?",
            "yield": "Of 500 orders, 40 were reworked and 10 were scrapped. What is the yield?",
            "capability": "LSL is 9.4, USL is 10.6, the mean is 10.1 and the standard deviation is 0.1. What is the capability index?",
            "spread": "The values are 4, 6, 8, 10 and 12. What is the standard deviation?",
            "budget": "The target is 99.9% a month. How large is the error budget in minutes?",
            "middle": "Changes took 2, 30, 4, 3 and 6 hours. What is the lead time for changes?"}[kind]
    open_ = calc.work(stem).right
    assert len(open_) > 1
    for r in open_:
        assert [round(x.value, 6) for x in calc.work(f"{stem} {r.say}").right] == [round(r.value, 6)]


def test_an_item_without_a_calculation_is_none():
    assert calc.work("Which document states the goal of a project?") is None
    assert calc.work("A test gives a p-value of 0.03 at a level of 0.05. What should the team conclude?") is None


def test_a_missing_number_is_named_and_the_read_line_supplies_it():
    stem = "LSL is 9.4, the mean is 10.1 and the standard deviation is 0.1. What is Cpk?"
    assert calc.work(stem).missing == ["usl"]
    assert right(stem, "usl=10.6") == [1.6667]
    with pytest.raises(calc.Unreadable, match="none of"):
        calc.work(stem, "speed=3")


@pytest.mark.parametrize("read", ["dpmo=0", "dpmo=1000000", "dpmo=nan", "dpmo=1e999"])
def test_numbers_that_make_no_sense_are_refused(read):
    with pytest.raises(calc.Unreadable):
        calc.work("A process has 3.4 DPMO. What is its sigma level?", read)


@pytest.mark.parametrize(("option", "value", "unit", "yes"), [
    ("1.67", 5 / 3, "", True), ("1.66", 5 / 3, "", False), ("1.7", 5 / 3, "", True), ("83.8%", 0.8379, "%", True), ("0.84", 0.8379, "%", True),
    ("6,000", 6000, "", True), ("6 days", 6, "", True), ("6 of 40", 6, "", False), ("none", 6, "", False),
])
def test_an_option_fits_within_its_last_printed_digit(option, value, unit, yes):
    assert calc.fits(option, value, unit) is yes


def test_a_new_value_is_printed_like_the_other_options():
    assert calc.written(0.8379, "94.3%", "%") == "83.8%"
    assert calc.written(6000, "30,000 DPMO", "") == "6,000 DPMO"
