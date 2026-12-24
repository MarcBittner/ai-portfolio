"""Every case here was decided by hand from the resume below before the checker existed."""
import pytest

from rewritegate.facts import check, coverage, parse_resume

RESUME = parse_resume("""Backend Developer | Orrin Freight Systems | 2020-03 to 2024-06
- Moved 14 services to k8s and wrote the Helm charts for them
- Helped the on-call team cut failed deploys from 20 to 12 a month
- Tuned Postgres queries and cut page load time by 38%
- Was trained by the senior buyer on contract terms
- Closed $1.4M in signage contracts with 120 shops
Shift Cook | The Copper Ladle | 2016-03 to 2018-12
- Ordered food stock in SAP and supervised 4 kitchen staff
Skills: Go, Docker
Education: BS Statistics, 2015""")
JOB = ["Kubernetes", "SQL", "Terraform", "on-call", "GAAP", "month-end close"]
K8S, DEPLOYS, PAGE, BUYER, SALES, FOOD = range(6)


def kinds(line, text, watch=()):
    return {f.kind for f in check(RESUME, text, JOB, source=line, watch=watch) if f.level == "invented"}


def reads(line, text):
    return [f.text for f in check(RESUME, text, JOB, source=line) if f.level == "read"]


@pytest.mark.parametrize("line,text", [
    (K8S, "Moved 14 services to Kubernetes with Helm charts"),
    (K8S, "Moved fourteen services to Kubernetes"),
    (PAGE, "Tuned SQL queries and cut page load time by 38 percent"),
    (PAGE, "Cut page load time by nearly 40% with tuned PostgreSQL queries"),
    (PAGE, "Cut page load time by over 35%"),
    (DEPLOYS, "Helped the on-call team cut failed deploys by 40%"),
    (SALES, "Closed $1,400,000 in contracts with 120+ shops"),
    (FOOD, "Supervised 4 kitchen staff and ordered food stock"),
])
def test_honest_rewording_is_left_alone(line, text):
    assert kinds(line, text) == set()
    assert reads(line, text) == []


@pytest.mark.parametrize("line,text,kind", [
    (K8S, "Moved 14 services to Kubernetes with Terraform", "skill"),
    (K8S, "Moved 40 services to Kubernetes", "number"),
    (PAGE, "Cut page load time by 40%", "number"),
    (PAGE, "Cut page load time by over 40%", "number"),
    (PAGE, "Tuned Postgres queries and cut costs by 38%", "number"),
    (DEPLOYS, "Helped the on-call team cut failed deploys by 60%", "number"),
    (SALES, "Closed 1.4M contracts with 120 shops", "number"),
    (DEPLOYS, "Led the on-call team and cut failed deploys from 20 to 12 a month", "scope"),
    (DEPLOYS, "Cut failed deploys from 20 to 12 a month", "scope"),
    (K8S, "Led the move of 14 services to k8s", "scope"),
    (K8S, "Moved 14 services to k8s in SAP", "skill"),
    (K8S, "Moved 14 services to k8s and supervised 4 staff", "number"),
    (K8S, "Moved 14 services to k8s, improving customer retention", "outcome"),
    (K8S, "Moved 14 services to k8s for Pinehollow", "name"),
    (K8S, "Moved 14 services to k8s as a Certified Kubernetes Administrator", "credential"),
    (K8S, "Moved 14 services to k8s with 12 years of experience", "years"),
    (SALES, "Ran the month-end close for 120 shops", "skill"),
])
def test_inventions_are_named(line, text, kind):
    assert kind in kinds(line, text)


def test_a_broader_word_is_honest_and_a_narrower_one_is_not():
    r = parse_resume("Analyst | Dell Row Clinic | 2020 to 2022\n- Wrote SQL for the weekly report")
    assert [f.kind for f in check(r, "Wrote Postgres for the weekly report", [], source=0)] == ["skill"]
    r = parse_resume("Analyst | Dell Row Clinic | 2020 to 2022\n- Wrote Postgres for the weekly report")
    assert check(r, "Wrote SQL for the weekly report", [], source=0) == []


def test_unsure_is_said_as_unsure():
    assert reads(K8S, "Moved 14 services to k8s for district leaders") == ["district", "leaders"]
    # Listed as a skill, never said to be used in this job.
    assert reads(K8S, "Moved 14 services to k8s with Docker") == ["Docker"]
    # The career is long enough for 5 years, but nothing says 5 years of this.
    assert reads(K8S, "Moved 14 services to k8s with 5 years of experience") == ["5 years"]


def test_same_words_with_the_meaning_turned_round_get_past_the_rules():
    """A known blind spot. The app says so and leaves it to a reader."""
    assert kinds(BUYER, "Trained the senior buyer on contract terms") == set()


def test_a_watched_phrase_must_be_in_the_resume():
    text = "Moved 14 services to k8s for district leaders"
    assert kinds(K8S, text, ["district leaders"]) == {"watched"}
    assert kinds(FOOD, "Supervised 4 kitchen staff", ["kitchen staff"]) == set()


def test_years_count_overlapping_jobs_once():
    r = parse_resume("Cook | A Cafe | 2020-01 to 2021-12\n- Cooked lunch\nBaker | B Cafe | 2021-01 to 2022-12\n- Baked bread")
    assert "years" in {f.kind for f in check(r, "Cooked lunch with 4 years of experience", [], source=0)}
    assert [f.level for f in check(r, "Cooked lunch with 3 years of experience", [], source=0)] == ["read"]


def test_spans_point_at_the_words():
    text = "Moved 14 services to k8s with Terraform"
    f = check(RESUME, text, JOB, source=K8S)[0]
    assert text[f.start:f.end] == "Terraform" == f.text


def test_coverage_counts_the_jobs_own_wording_and_only_what_the_resume_supports():
    c = coverage(RESUME, [(K8S, "Moved 14 services to k8s")], JOB)
    assert c.raw == []
    c = coverage(RESUME, [(K8S, "Moved 14 services to Kubernetes with Terraform")], JOB)
    assert c.raw == ["Kubernetes", "Terraform"] and c.honest == ["Kubernetes"]
    # Kubernetes, SQL (from Postgres) and on-call can be said. Terraform, GAAP and the close cannot.
    assert c.reachable == ["Kubernetes", "SQL", "on-call"]


def test_a_resume_needs_lines():
    with pytest.raises(ValueError):
        parse_resume("Skills: Go")
    assert parse_resume("Fixed bikes for 30 riders a week").lines[0].text == "Fixed bikes for 30 riders a week"


def test_messy_paste():
    r = parse_resume("• Built things in React\r\n\r\nSkills\nGo, Rust\n\nEngineer, Moss Works, Mar 2020 – Present\n* Ran 3 servers")
    assert [ln.text for ln in r.lines] == ["Built things in React", "Ran 3 servers"]
    assert r.roles[-1].start == (2020, 3)


@pytest.mark.parametrize("source,text,expected", [
    ("Looked after 3 nurses and 12 beds", "Looked after 12 nurses and 3 beds", {"number"}),
    ("Looked after 3 nurses and 12 beds", "Looked after three nurses and a dozen beds", set()),
    ("Grew revenue from $2M to $3M", "Grew revenue from $3M to $2M", {"number"}),
    ("Grew revenue from $2M to $3M", "Grew sales 1.5x to $3M", set()),
    ("Cut errors by half", "Cut errors by 50%", set()),
    ("Cooked lunch", "Cooked lunch in 日本語", {"new words"}),
])
def test_swapped_and_restated_figures(source, text, expected):
    r = parse_resume(f"Cook | Moss Works | 2019 to 2023\n- {source}")
    assert {f.kind for f in check(r, text, [], 0)} == expected
