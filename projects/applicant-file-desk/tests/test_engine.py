from filedesk import engine, evaluate, samples

FILES = {f["key"]: f for f in samples.FILES}


def check(key, **kw):
    f = FILES[key]
    return engine.check_file(f["applicant"], f["documents"], f["rent"], **kw)


def test_rewritten_stubs_are_held_and_their_income_is_not_counted():
    r = check("rewritten")
    assert r["verdict"] == "needs a person"
    assert any(x["check"] == "deposit" for x in r["findings"])
    assert r["monthly_income"] == 0
    assert "Nothing has been declined" in r["message"]


def test_honest_files_pass_with_the_right_income():
    assert (check("clean")["verdict"], check("clean")["monthly_income"]) == ("verified", round(250_000 * 26 / 12))
    assert check("gig")["verdict"] == "verified"


def test_reviewer_accepting_every_finding_with_a_reason_counts_the_income():
    held = check("rewritten")
    r = check("rewritten", accepted={x["id"]: "called payroll" for x in held["findings"]})
    assert r["verdict"] == "verified by the reviewer" and r["monthly_income"] > 0
    assert check("rewritten", accepted={x["id"]: "  " for x in held["findings"]})["verdict"] == "needs a person"


def test_measured_misses_are_reported_not_hidden():
    e = evaluate.run(set())
    assert {m.split(" (")[0] for m in e["passed_but_should_not"]} == {"all documents forged alike"}
    assert not e["held_but_honest"] and e["income_wrong_when_passed"] == 0
    assert len(evaluate.run({"deposit"})["passed_but_should_not"]) > len(e["passed_but_should_not"])
