from conftest import who

KINDS = {"flyer", "fact_sheet", "pitch_book", "social", "sms"}


def test_page_has_three_screens_and_health(client):
    page = client.get("/").text
    for marker in ("1 Review queue", "2 Claim review", "3 Legal and record", "Try this", "Where AI is used",
                   "All firms, funds, people and rules are fictional"):
        assert marker in page
    assert client.get("/health").json()["status"] == "ok"


def test_queue_shows_five_assets_of_five_types(client):
    rows = client.get("/api/assets").json()
    assert [r["id"] for r in rows] == ["A-101", "A-102", "A-103", "A-104", "A-105"]
    assert {r["kind"] for r in rows} == KINDS
    by = {r["id"]: r for r in rows}
    assert {k: v["open_flags"] for k, v in by.items()} == {"A-101": 5, "A-102": 1, "A-103": 2, "A-104": 2, "A-105": 1}
    assert by["A-103"]["status"] == "escalated" and by["A-103"]["legal_open"] == 1
    assert by["A-101"]["owner"] == "Priya Anand" and by["A-101"]["reviewer"] == "Dana Okoye"
    assert all(r["status"] in {"in review", "escalated"} for r in rows)


def test_queue_submit_adds_a_flagged_asset(client):
    sample = client.get("/api/meta").json()["sample"]
    body = {"kind": "flyer", "title": "New draft", "fund": "Cedar Row Growth Fund", "text": sample, **who("Priya Anand", "marketing")}
    made = client.post("/api/assets", json=body).json()
    assert made["id"] == "A-106" and made["open_flags"] == 2
    assert len(client.get("/api/assets").json()) == 6
    assert client.post("/api/assets", json={**body, **who()}).status_code == 403


def test_claim_review_cites_rule_and_quotes_claim(client):
    a = client.get("/api/assets/A-101").json()
    claim = a["claims"][1]
    f = claim["findings"][0]
    assert f["rule"] == "GUARANTEE" and f["citation"] == "Marketing Policy 2.1" and f["words"].lower() == "guaranteed"
    assert f["waivable"] is False and "guaranteed" in claim["text"]
    assert [c["n"] for c in a["claims"] if c["open"]] == [0, 1, 2, 3, 4]


def test_precedent_shows_use_count_and_people(client):
    claim = client.get("/api/assets/A-101").json()["claims"][0]
    p = claim["precedents"][0]
    assert p["id"] == "P-1" and p["times_used"] == 4 and p["used_by"] == ["Dana Okoye", "Ravi Menon", "Tess Albright"]
    assert p["wording"] == "The Northfield Income Fund aims to pay monthly income."


def test_apply_precedent_changes_state_and_counts_use(client):
    r = client.post("/api/assets/A-101/claims/0/apply", json={"source": "P-1", **who("Priya Reviewer", "compliance")})
    assert r.status_code == 200
    d = r.json()["claims"][0]["decision"]
    assert d["action"] == "rewrite" and d["source"] == "P-1"
    assert r.json()["open_flags"] == 4
    p = next(p for p in client.get("/api/precedents").json() if p["id"] == "P-1")
    assert p["times_used"] == 5 and p["used_by"][-1] == "Priya Reviewer"
    assert r.json()["audit"][-1]["action"] == "applied precedent"


def test_precedent_number_template_uses_the_claims_own_number(client):
    r = client.post("/api/assets/A-101/claims/3/apply", json={"source": "P-3", **who()}).json()
    assert r["claims"][3]["decision"]["text"] == '"I sleep better now," says a client since 2021, who was not paid for this statement.'


def test_precedent_that_no_longer_passes_is_refused_and_audited(client):
    r = client.post("/api/assets/A-105/claims/0/apply", json={"source": "P-6", **who()})
    assert r.status_code == 409 and "3.3" in r.json()["detail"]
    a = client.get("/api/assets/A-105").json()
    assert a["claims"][0]["decision"] is None
    assert a["audit"][-1]["action"] == "precedent refused"
    assert next(p for p in client.get("/api/precedents").json() if p["id"] == "P-6")["times_used"] == 5


def test_precedent_is_scoped_to_its_fund(client):
    a103 = client.get("/api/assets/A-103").json()
    assert a103["claims"][1]["precedents"] == []
    r = client.post("/api/assets/A-103/claims/1/apply", json={"source": "P-6", **who()})
    assert r.status_code == 409 and "does not apply" in r.json()["detail"]


def test_manual_rewrite_must_pass_and_then_signs_off_and_is_remembered(client):
    bad = client.post("/api/assets/A-105/claims/0/decision", json={"action": "rewrite", "text": "Northfield Income Fund: the fund returned 6.3% net since inception.", **who()})
    assert bad.status_code == 409
    good = "Northfield Income Fund: the fund returned 6.3% net since inception. Past performance does not guarantee future results."
    ok = client.post("/api/assets/A-105/claims/0/decision", json={"action": "rewrite", "text": good, **who()})
    assert ok.status_code == 200
    done = client.post("/api/assets/A-105/approve", json=who()).json()
    assert done["status"] == "approved" and good in done["final_text"]
    learned = [p for p in client.get("/api/precedents").json() if p["id"] == "P-7"]
    assert learned and learned[0]["wording"].count("{0}") == 1 and learned[0]["fund"] == "Northfield Income Fund"
    assert done["audit"][-1]["action"] == "precedent recorded"
    assert client.post("/api/assets/A-105/claims/0/decision", json={"action": "remove", **who()}).status_code == 409


def test_signoff_blocked_until_every_flag_has_a_decision(client):
    r = client.post("/api/assets/A-101/approve", json=who())
    assert r.status_code == 409 and "1, 2, 3, 4, 5" in r.json()["detail"]
    assert r.json()["asset"]["audit"][-1]["action"] == "sign-off refused"


def test_waive_needs_waivable_rule_and_reason(client):
    assert client.post("/api/assets/A-101/claims/1/decision", json={"action": "waive", "reason": "marketing asked nicely", **who()}).status_code == 409
    assert client.post("/api/assets/A-101/claims/0/decision", json={"action": "waive", "reason": "short", **who()}).status_code == 409
    ok = client.post("/api/assets/A-101/claims/0/decision", json={"action": "waive", "reason": "Named dated source on file.", **who()})
    assert ok.status_code == 200 and ok.json()["claims"][0]["decision"]["action"] == "waive"


def test_escalation_queue_and_legal_decision_applies_to_later_assets(client):
    q = client.get("/api/legal").json()
    assert [e["id"] for e in q["open"]] == ["E-1"] and q["open"][0]["claim"].startswith("In back-tested")
    before = client.get("/api/assets/A-104").json()["claims"][1]
    assert before["legal"] == [] and before["precedents"] == []
    body = {"stance": "permit_with_wording", "interpretation": "Back-tested results are not permitted in retail material of any type.",
            "wording": "Our strategy is designed to limit losses when markets drop.", "keywords": "", **who("Marcus Hale", "legal")}
    r = client.post("/api/escalations/E-1/decision", json=body)
    assert r.status_code == 200 and r.json()["interpretation"]["id"] == "LI-1"
    a103 = client.get("/api/assets/A-103").json()
    assert a103["status"] == "in review" and a103["claims"][0]["decision"]["source"] == "LI-1"
    after = client.get("/api/assets/A-104").json()
    assert after["claims"][1]["legal"][0]["id"] == "LI-1"
    assert after["claims"][1]["precedents"][0]["id"] == "LI-1" and after["claims"][1]["precedents"][0]["source"] == "legal interpretation"
    assert any(e["action"] == "interpretation applies" for e in after["audit"])
    used = client.post("/api/assets/A-104/claims/1/apply", json={"source": "LI-1", **who()}).json()
    assert used["claims"][1]["decision"]["source"] == "LI-1"
    assert client.get("/api/legal").json()["interpretations"][0]["times_used"] == 2
    assert client.get("/api/legal").json()["open"] == []


def test_escalate_then_legal_gates_the_claim(client):
    r = client.post("/api/assets/A-104/claims/0/escalate", json={"reason": "Promised return in a public post.", **who()})
    assert r.status_code == 200 and r.json()["status"] == "escalated"
    waiting = client.post("/api/assets/A-104/claims/0/decision", json={"action": "remove", **who()})
    assert waiting.status_code == 409 and "Waiting on Legal" in waiting.json()["detail"]
    blocked = client.post("/api/assets/A-104/approve", json=who())
    assert "Waiting on Legal: E-2" in blocked.json()["detail"]


def test_only_hard_flags_go_to_legal(client):
    r = client.post("/api/assets/A-102/claims/1/escalate", json={"reason": "I would like a second opinion.", **who()})
    assert r.status_code == 409 and "unwaivable" in r.json()["detail"]
    short = client.post("/api/assets/A-104/claims/0/escalate", json={"reason": "no", **who()})
    assert short.status_code == 409


def test_prohibit_ruling_blocks_wording_and_re_escalation(client):
    client.post("/api/assets/A-104/claims/1/escalate", json={"reason": "Back-tested claim on social media.", **who()}).json()
    body = {"stance": "prohibit", "interpretation": "Any claim about avoiding market drops is not permitted.",
            "wording": "", "keywords": "avoided most market drops", **who("Marcus Hale", "legal")}
    assert client.post("/api/escalations/E-2/decision", json=body).status_code == 200
    a = client.get("/api/assets/A-104").json()
    assert a["status"] == "in review" and a["claims"][1]["decision"] is None
    sneaky = client.post("/api/assets/A-104/claims/1/decision", json={"action": "rewrite", "text": "Our strategy avoided most market drops in the past.", **who()})
    assert sneaky.status_code == 409 and "LI-1" in sneaky.json()["detail"]
    fine = client.post("/api/assets/A-104/claims/1/decision", json={"action": "rewrite", "text": "Our strategy is built around risk limits.", **who()})
    assert fine.status_code == 200


def test_roles_are_enforced(client):
    body = {"stance": "prohibit", "interpretation": "Nothing hypothetical in retail material, ever.", "wording": "", "keywords": "", **who()}
    assert client.post("/api/escalations/E-1/decision", json=body).status_code == 403
    assert client.post("/api/assets/A-102/claims/1/decision", json={"action": "remove", **who("Priya Anand", "marketing")}).status_code == 403
    assert client.post("/api/assets/A-102/approve", json=who("Marcus Hale", "legal")).status_code == 403
    assert client.put("/api/policy/GUARANTEE/citation", json={"citation": "Firm Policy G-1", "role": "legal"}).status_code == 403


def test_legal_wording_must_pass_the_same_checks(client):
    body = {"stance": "permit_with_wording", "interpretation": "Allowed with a different framing, reviewed today.",
            "wording": "In back-tested results our strategy still avoided most drops.", "keywords": "", **who("Marcus Hale", "legal")}
    r = client.post("/api/escalations/E-1/decision", json=body)
    assert r.status_code == 409 and "3.4" in r.json()["detail"]
    assert client.get("/api/legal").json()["open"][0]["id"] == "E-1"


def test_policy_citation_is_configurable(client):
    r = client.put("/api/policy/GUARANTEE/citation", json={"citation": "Firm Policy MKT-7", "role": "compliance"})
    assert r.status_code == 200
    assert client.get("/api/assets/A-101").json()["claims"][1]["findings"][0]["citation"] == "Firm Policy MKT-7"


def test_unknown_asset_and_bad_input(client):
    assert client.get("/api/assets/A-999").status_code == 404
    assert client.post("/api/assets", json={"kind": "flyer", "text": "hi", **who("Priya Anand", "marketing")}).status_code == 409
    assert client.post("/api/assets", json={"kind": "mural", "text": "A long enough sentence here.", **who("Priya Anand", "marketing")}).status_code == 409
    assert client.post("/api/assets/A-101/claims/9/decision", json={"action": "remove", **who()}).status_code == 409


def test_reset_restores_seed(client):
    client.post("/api/assets/A-101/claims/0/apply", json={"source": "P-1", **who()})
    client.post("/api/reset")
    a = client.get("/api/assets/A-101").json()
    assert a["claims"][0]["decision"] is None
    assert next(p for p in client.get("/api/precedents").json() if p["id"] == "P-1")["times_used"] == 4
    assert len(client.get("/api/precedents").json()) == 6


def _legal_view_source(client):
    page = client.get("/").text
    start = page.index("view.replaceChildren(", page.index("async function renderLegal"))
    return page[start:start + 2500]


def test_legal_view_never_passes_null_to_replace_children(client):
    assert ": null" not in _legal_view_source(client)


def test_exam_record_heading_is_its_own_element(client):
    src = _legal_view_source(client)
    assert 'h("div", { class: "card-title", id: "record-title" }, h("b", {}, "Exam-ready record"))' in src
    assert 'h("b", {}, "Exam-ready record"), h("label"' not in src
