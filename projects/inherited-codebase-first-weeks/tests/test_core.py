from firstweeks import evalrun, note, pin, plan, scan
from firstweeks.companies import COMPANIES


def test_labelled_cases_all_pass():
    report = evalrun.run()
    assert [c["case"] for c in report["cases"] if not c["ok"]] == []


def test_blocked_patch_shows_the_money_it_would_move():
    result = pin.review("kennel", "b")
    assert result["unasked_changes"] > 0
    assert result["examples"][0]["today"] != result["examples"][0]["patched"]


def test_every_fix_comes_after_what_it_depends_on():
    for company in COMPANIES.values():
        weeks = plan.plan(scan.scan(company["files"], company["next_module"]), company["backlog"])
        when = {s["id"]: w["week"] for w in weeks for s in w["fix"]}
        for w in weeks:
            for step in w["fix"]:
                assert all(when[d] <= w["week"] for d in step["after"])
        assert all(w["ship"] for w in weeks)


def test_note_validator_rejects_invented_numbers_and_promises():
    company = COMPANIES["kennel"]
    f = note.facts(company, plan.plan(scan.scan(company["files"], company["next_module"]), company["backlog"]))
    assert note.problems(note.template(f), f) == []
    bad = note.problems("We guarantee 99 percent uptime and waive the first late invoice.", f)
    assert "number 99" in bad and "promise 'guarantee'" in bad
