from readydesk import data, drafts, engine


def status(state, cid):
    return next(r for r in engine.control_rows(state) if r["id"] == cid)["status"]


def test_leaver_with_active_account_fails_until_disabled():
    state = engine.new_state()
    assert status(state, "C02") == "failing"
    engine.act(state, "disable", "u08")
    assert status(state, "C02") == "ready"


def test_finishing_the_access_review_renews_its_evidence():
    state = engine.new_state()
    for user in ("u03", "u04", "u12"):
        assert status(state, "C03") == "failing"
        engine.act(state, "review_keep", user)
    assert status(state, "C03") == "ready"


def test_person_produced_evidence_cannot_be_collected():
    state = engine.new_state()
    try:
        engine.act(state, "collect", "E12")
    except ValueError:
        return
    raise AssertionError("collected evidence a person has to produce")


def test_roadmap_holds_only_open_gaps_and_every_control_maps():
    rows = engine.control_rows(engine.new_state())
    assert {g["id"] for g in engine.roadmap(rows)} == {r["id"] for r in rows if r["status"] != "ready"}
    assert all(r["soc2"] and r["nist"] for r in rows)
    assert all(any(e["control"] == r["id"] for e in data.evidence()) for r in rows)


def test_draft_check_rejects_overclaims_and_foreign_evidence():
    rows = [r for r in engine.control_rows(engine.new_state()) if r["id"] == "C01"]
    assert "does not admit the open gap" in drafts.problems("Yes, MFA protects the service [E01].", rows)
    assert any("not in this request" in p for p in drafts.problems("There is a gap [E09].", rows))
    assert any("number" in p for p in drafts.problems("There is a gap for 97 users [E01].", rows))
    assert drafts.problems(drafts.template(rows), rows) == []


def test_draft_check_rejects_one_laptop_read_as_all():
    rows = [r for r in engine.control_rows(engine.new_state()) if r["id"] == "C06"]
    assert any("affected" in p for p in drafts.problems("Company laptops are not encrypted [E06].", rows))


def test_draft_check_reads_each_sentence():
    rows = [r for r in engine.control_rows(engine.new_state()) if r["id"] in ("C02", "C03")]
    text = "Access removed when Hugo Barros left [E02]. Carla Mendes has not been reviewed [E03]."
    assert "presents a gap as working in one of its sentences" in drafts.problems(text, rows)


def test_template_passes_its_own_check_for_each_request():
    state = engine.new_state()
    for request in data.REQUESTS:
        rows = [r for r in engine.control_rows(state) if r["id"] in request[3]]
        assert drafts.problems(drafts.template(rows), rows) == [], request[0]


def test_stale_platform_evidence_can_be_collected_again():
    state = engine.new_state()
    engine.act(state, "train", "u05")
    assert status(state, "C05") == "stale evidence"
    engine.act(state, "collect", "E05")
    assert status(state, "C05") == "ready"
