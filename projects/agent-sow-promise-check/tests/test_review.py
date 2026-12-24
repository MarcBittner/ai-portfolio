"""Wording a real SOW uses, prices that go stale, and model drafts that try to get past the check."""
import pytest
from fastapi.testclient import TestClient

from sowcheck import ai, rules, samples
from sowcheck.main import app
from sowcheck.models import Deal, Step

client = TestClient(app)
HELD = Step(id="pay", name="Release payment", volume=100, minutes=6, consequence="irreversible", access="api",
            labelled=40, spike_accuracy=0.97)


def deal(sow, step=HELD, **kw):
    return Deal(**{**dict(title="t", fee=10_000_000, team=3, day_cost=900, sow=sow, steps=[step]), **kw})


def kinds(sow, **kw):
    return {f["kind"] for f in rules.check(deal(sow, **kw))["lines"][0]["findings"]}


@pytest.mark.parametrize("sow,kind", [
    ("The agent acts on its own.", "autonomy"),
    ("Payments are released with no manual intervention.", "autonomy"),
    ("The solution offers zero-touch processing.", "autonomy"),
    ("The agent releases payments without approval.", "autonomy"),
    ("The agent will resolve ninety percent of cases.", "autonomy"),
    ("The agent works with an error rate below 1%.", "accuracy"),
    ("The agent makes zero errors.", "accuracy"),
    ("Go-live is in 1 month.", "timeline"),
    ("The solution will be live in two weeks.", "timeline"),
    ("Delivery will complete within 10 business days.", "timeline"),
    ("The solution goes live by March 31.", "timeline"),
    ("The agent will deliver $500,000 in annual savings.", "guarantee"),
    ("The solution will increase productivity by 40%.", "guarantee"),
    ("The project will pay for itself in the first year.", "guarantee"),
])
def test_promises_in_other_words_are_caught(sow, kind):
    assert kind in kinds(sow)


@pytest.mark.parametrize("sow", [
    "The client will provide all test data within 2 weeks of delivery start.",
    "Any other system is out of scope.",
    "Any change is handled by change order.",
    "The team gives support for 2 weeks after go-live.",
    "The agent works with an error rate below 20%.",
])
def test_harmless_sentences_are_left_alone(sow):
    assert kinds(sow) == set()


def test_months_are_compared_as_weeks():
    # 5 + 8 + 8 + 45 = 66 days for three people is ceil(66 / 15) = 5 weeks; 4 months is 17 weeks
    assert rules.check(deal("x."))["estimate"]["weeks_likely"] == 5
    assert kinds("Go-live is in 4 months.") == set()


def test_a_benefit_to_the_client_is_not_a_client_duty_and_a_customer_can_have_duties():
    def missing(sow):
        return {f["kind"] for f in rules.check(deal(sow))["document"]}
    assert "client" in missing("The client will receive a working agent.")
    assert "client" not in missing("The customer shall provide test access.")


def test_a_price_in_the_text_that_no_longer_matches_is_flagged_and_replaced():
    d = samples.SAMPLES["utility"].model_copy(update={"contract": "split"})
    d = d.model_copy(update={"sow": rules.apply_all(d)})
    assert rules.check(d)["verdict"] == "ready" and "$83,077" in d.sow
    steps = [s.model_copy(update={"labelled": 2000, "spike_accuracy": 0.995}) if s.id == "match" else s
             for s in d.steps]
    moved = d.model_copy(update={"steps": steps})
    r = rules.check(moved)
    assert r["verdict"] == "fix"
    assert [f["kind"] for x in r["lines"] for f in x["findings"]] == ["price"]
    assert "$66,462" in r["fixed_sow"] and "$83,077" not in r["fixed_sow"]
    assert rules.check(moved.model_copy(update={"sow": r["fixed_sow"]}))["verdict"] == "ready"


def test_going_back_to_one_fee_and_split_again_leaves_one_price_in_the_text():
    d = samples.SAMPLES["utility"].model_copy(update={"contract": "split"})
    d = d.model_copy(update={"sow": rules.apply_all(d), "contract": "fixed", "fee": 221_538})
    text = rules.apply_all(d)
    assert text.count("$") == 1 and "$221,538" in text
    back = rules.apply_all(d.model_copy(update={"sow": text, "contract": "split"}))
    assert back.count("$") == 2 and "$83,077" in back and "$138,462" in back


def test_a_fee_in_the_readers_own_text_must_match_the_fee_being_checked():
    assert kinds("The fixed fee is $90,000.", fee=120_000) == {"price"}
    assert kinds("The fixed fee is $120,000, paid in three parts of $40,000.", fee=120_000) == set()
    assert kinds("Change orders are priced at $200 per hour.", fee=120_000) == set()


def test_a_step_without_keywords_is_found_by_its_own_name():
    read = HELD.model_copy(update={"id": "read", "name": "Extract fields", "consequence": "reversible",
                                   "labelled": 500, "spike_accuracy": 0.99, "keywords": ["extract"]})
    d = Deal(title="t", fee=1, team=1, day_cost=1, sow="Payment runs unattended.", steps=[read, HELD])
    why = rules.check(d)["lines"][0]["findings"][0]["why"]
    assert "Release payment" in why


def test_acting_alone_is_tied_to_the_test_it_has_to_pass():
    d = samples.SAMPLES["utility"]
    assert "once it tests at 95% accuracy" in rules.check(d)["lines"][0]["rewrite"]


@pytest.mark.parametrize("change", [
    lambda t: t + "\nThe agent pays suppliers by itself.",
    lambda t: t + "\nThe agent is right in ninety-nine percent of cases.",
    lambda t: t.replace("a named client user approves each action", "approvals are logged") + "\nNo approval needed.",
    lambda t: t.replace(' and "Release the hold and pay", and a named', ", and a named"),
    lambda t: t + "\n" + "x" * 13_000,
])
def test_model_draft_with_a_hidden_promise_is_rejected(change):
    d = samples.SAMPLES["utility"]
    good = ai.rule_draft(d)
    assert change(good) != good
    out = ai.draft(d, chat=lambda *a: (change(good), "m"))
    assert not out["by_model"] and "rejected" in out["checked"]


def test_errors_name_the_field_on_the_screen():
    bad = client.get("/api/samples").json()["utility"]
    bad["steps"][1]["spike_accuracy"] = 1.5
    bad["fee"] = -1
    said = client.post("/api/check", json=bad).json()["detail"]
    assert "Step 2, prototype accuracy" in said and "Fixed fee must be 0 or more" in said and "Input should" not in said


def test_twelve_long_steps_still_give_a_draft_that_can_be_used():
    steps = [HELD.model_copy(update={"id": f"s{i}", "name": f"{i} ".ljust(80, "n")}) for i in range(12)]
    d = Deal(title="t", fee=1, team=1, day_cost=1, sow="", steps=steps)
    body = {**d.model_dump(), "sow": ai.rule_draft(d)}
    assert client.post("/api/check", json=body).status_code == 200
