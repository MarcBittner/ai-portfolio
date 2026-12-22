from partner_api import contracts

FILING = {"given_name": "Nia", "family_name": "Osei", "birth_date": "1991-04-02", "category": "B2", "stay_days": 40}


def test_live_responses_match_both_published_contracts(migrated, partner):
    for version in ("v1", "v2"):
        items = partner.get(f"/{version}/applications?limit=50").get_json()["items"]
        assert len(items) == 50
        assert [e for i in items for e in contracts.validate(i, contracts.SCHEMAS[version])] == []
    v1 = partner.get("/v1/applications")
    assert v1.headers["Deprecation"] == "true" and "successor-version" in v1.headers["Link"]
    assert "Deprecation" not in partner.get("/v2/applications").headers


def test_gate_allows_additions_and_refuses_breaking_changes():
    found = {n: contracts.breaking_changes(contracts.SCHEMAS["v2"], s) for n, s in contracts.proposals().items()}
    assert found["add an office field"] == []
    assert "$.category: removed" in found["rename category to visa_class"]
    assert found["add a withdrawn status"]


def test_retried_filing_creates_one_application(seeded, partner):
    headers = {"Idempotency-Key": "k1"}
    first = partner.post("/v2/applications", json=FILING, headers=headers)
    again = partner.post("/v2/applications", json=FILING, headers=headers)
    assert (first.status_code, again.status_code) == (201, 200)
    assert first.get_json() == again.get_json()
    other = partner.post("/v2/applications", json={**FILING, "stay_days": 41}, headers=headers)
    assert other.status_code == 409


def test_bad_bodies_get_problem_details(seeded, partner):
    for change in ({"stay_days": 0}, {"birth_date": "02/04/1991"}, {"category": "Z9"}, {"given_name": "x" * 61}):
        r = partner.post("/v2/applications", json={**FILING, **change}, headers={"Idempotency-Key": "bad"})
        assert r.status_code == 422 and r.mimetype == "application/problem+json", change


def test_stale_etag_cannot_decide(seeded, partner):
    filed = partner.post("/v2/applications", json=FILING, headers={"Idempotency-Key": "e1"})
    url = f"/v2/applications/{filed.get_json()['id']}/adjudicate"
    assert partner.post(url).status_code == 428
    filed.headers["ETag"] = "W/" + filed.headers["ETag"]
    assert partner.post(url, headers={"If-Match": filed.headers["ETag"]}).get_json()["status"] == "approved"
    assert partner.post(url, headers={"If-Match": filed.headers["ETag"]}).status_code == 412


def test_page_and_health_come_from_django(seeded, core):
    assert b"Flask" in core.get("/").content
    assert core.get("/health").json()["status"] == "ok"
    assert core.post("/api/ops/backfill").status_code == 200
