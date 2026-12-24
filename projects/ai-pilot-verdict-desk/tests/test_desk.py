import pytest

from pilotdesk.desk import Pilot, Settings, decide, fair_test
from pilotdesk.log import BadLog, Case, parse


def pilot_log(saving=6.0, bad_children=0, reads=100, spread=0.0, reviewers=6):
    """Each reviewer does equal work both ways. Usual work takes 30 minutes and 4% of read cases are wrong."""
    rows = []
    for r in range(reviewers):
        for group in ("Adults", "Under 21"):
            for arm in ("ai", "usual"):
                own = saving + spread * (r - (reviewers - 1) / 2)
                wrong = 4 + (bad_children if arm == "ai" and group == "Under 21" else 0)
                for i in range(100):
                    read = None if i >= reads else "wrong" if i < wrong * reads / 100 else "right"
                    rows.append(Case("P", f"{r}{group}{arm}{i}", "k", group, f"r{r}", arm,
                                     30 - (own if arm == "ai" else 0), 0, read))
    return rows


# 12,000 cases at $60 an hour is $12,000 a minute, so $24,000 a year is paid back by 2 minutes a case.
P = Pilot(name="P", owner="Review", annual_cases=12_000, hourly_rate=60, yearly_cost=24_000)


def one(rows, pilot=P, **settings):
    return decide(rows, [pilot], Settings(**settings))["pilots"][0]


def test_a_clear_saving_with_enough_reads_goes_live():
    r = one(pilot_log(spread=0.5))
    assert r["verdict"] == "go" and r["break_even"] == pytest.approx(2)
    assert r["hours_year"] == pytest.approx(1200) and r["net_year"] == pytest.approx(48_000)


def test_harm_to_one_group_blocks_the_pilot_and_leaving_it_out_recovers_the_rest():
    rows = pilot_log(bad_children=10, spread=0.5)
    r = one(rows)
    assert r["verdict"] == "fix" and "Under 21" in " ".join(r["why"])
    narrowed = one(rows, P.model_copy(update={"left_out": ["Under 21"]}))
    assert narrowed["verdict"] == "go" and narrowed["left_out"] == ["Under 21"]
    # Half the cases must now carry the whole running cost.
    assert narrowed["break_even"] == pytest.approx(4) and narrowed["hours_year"] == pytest.approx(600)
    assert "Under 21" in narrowed["action"]


def test_narrowing_can_cost_a_pilot_its_business_case():
    r = one(pilot_log(saving=3, bad_children=10), P.model_copy(update={"left_out": ["Under 21"]}))
    assert r["break_even"] == pytest.approx(4) and r["verdict"] == "stop"


def test_a_group_the_evidence_clears_cannot_be_left_out():
    d = decide(pilot_log(), [P.model_copy(update={"left_out": ["Under 21"]})], Settings())
    assert d["pilots"][0]["left_out"] == [] and "Under 21" in d["notices"][0]


def test_too_few_reads_asks_for_a_number_of_reads():
    r = one(pilot_log(reads=15))
    # 90 per arm and group are there. The usual rate is (12 + 1) / (180 + 2) = 7.143%, so 513 per arm are needed.
    assert r["verdict"] == "test"
    assert [g["more_reads"] for g in r["groups"]] == [846, 846] and r["more_reads"] == 1692


def test_running_cost_decides_whether_the_same_saving_pays():
    assert one(pilot_log(saving=1, spread=0.1))["verdict"] == "stop"
    cheap = P.model_copy(update={"yearly_cost": 6_000})
    assert one(pilot_log(saving=1, spread=0.1), cheap)["verdict"] == "go"


def test_a_stricter_limit_takes_a_go_back():
    rows = pilot_log(spread=0.5)
    assert one(rows, limit_points=4)["verdict"] == "go"
    assert one(rows, limit_points=1)["verdict"] == "test"


def test_volunteers_only_means_run_the_test_again():
    rows = [c for c in pilot_log() if (c.arm == "ai") == (c.reviewer < "r3")]
    assert one(rows)["verdict"] == "redo"


def test_second_reads_go_first_where_they_settle_the_most_money():
    small, big = pilot_log(reads=15), [c._replace(pilot="Big") for c in pilot_log(reads=15)]
    d = decide(small + big, [P, P.model_copy(update={"name": "Big", "annual_cases": 120_000})], Settings(reads_per_week=200))
    assert [(x["pilot"], x["reads"], x["done_week"]) for x in d["reads"]] == [("Big", 1692, 9), ("P", 1692, 17)]


def test_the_assignment_sheet_is_balanced_for_every_reviewer_and_kind():
    sheet = fair_test(pilot_log(), 8)
    assert len(sheet) == 6
    for row in sheet:
        assert row["order"].count("ai") == row["order"].count("usual") == 4
        assert row["order"][:4].count("ai") == 2
    assert fair_test(pilot_log(), 8) == sheet


HEAD = "pilot,case_id,case_type,member_group,reviewer,arm,minutes,rework_minutes,second_read\n"


def test_bad_rows_are_named_and_left_out():
    good = "".join(f"P,{i},k,Adults,r1,AI,10,,right\n" for i in range(30))
    rows, bad = parse(HEAD + good + "P,3,k,Adults,r1,ai,10,,\nP,99,k,Adults,r1,robot,10,,\n")
    assert len(rows) == 30 and len(bad) == 2
    assert bad[0].startswith("Line 32") and "twice" in bad[0] and "robot" in bad[1]


@pytest.mark.parametrize(("text", "says"), [
    ("", "empty"), (HEAD, "no cases"), ("pilot,minutes\nP,3\n", "Missing"),
    (HEAD.replace("case_type", "case_type,Date of Birth"), "Remove the column"),
    (HEAD + "P,1,k,A,r,ai,nan,,\n", "cannot be used"), (HEAD + "P,1,k,A,r,ai,-4,,\n", "cannot be used"),
    ('pilot,"case_id\n', "Missing"),
])
def test_a_log_that_cannot_be_trusted_is_refused(text, says):
    with pytest.raises(BadLog, match=says):
        parse(text)
