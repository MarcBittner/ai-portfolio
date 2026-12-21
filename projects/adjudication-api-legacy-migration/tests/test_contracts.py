from adjudication_api import contracts


def test_live_responses_match_the_published_schemas(synced):
    out = synced.get("/api/contract-check").json()
    assert out["all_valid"] is True, out
    assert len(out["checked"]) == 6


def test_contract_check_before_sync_says_so(client):
    assert client.get("/api/contract-check").json()["checked"] == []


def test_v1_is_flat_and_marked_deprecated(synced):
    resp = synced.get("/api/v1/applications?limit=1")
    item = resp.json()["items"][0]
    assert set(item) == {"id", "legacy_id", "name", "dob", "country", "visa_class", "status"}
    assert item["status"] in "PADR"
    assert resp["Deprecation"] == "true"
    assert "Sunset" in resp
    assert "/api/v2/applications" in resp["Link"]


def test_v2_nests_the_applicant_and_carries_the_decision(synced):
    synced.post("/api/ops/adjudicate-all")
    item = synced.get("/api/v2/applications?limit=1").json()["items"][0]
    assert item["applicant"]["family_name"]
    assert item["decision"]["outcome"] in {"approved", "denied", "referred"}
    assert "Deprecation" not in synced.get("/api/v2/applications")


def test_cursor_paging_visits_every_row_once(synced):
    seen, cursor = [], 0
    while cursor is not None:
        page = synced.get(f"/api/v2/applications?limit=10&cursor={cursor}").json()
        seen += [i["id"] for i in page["items"]]
        cursor = page["next_cursor"]
    assert len(seen) == len(set(seen)) == 34


def test_status_filter_and_bad_paging(synced):
    assert synced.get("/api/v2/applications?status=pending&limit=50").json()["items"]
    bad = synced.get("/api/v2/applications?limit=abc")
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "bad_paging"


def test_validator_flags_a_broken_payload():
    broken = {"id": 1, "legacy_id": "L1", "name": "A B", "dob": "1980-01-01", "country": "BR",
              "visa_class": "B1", "status": "approved"}
    errors = contracts.validate(contracts.APPLICATION_V1, broken)
    assert errors == ["$.status: 'approved' not in ['P', 'A', 'D', 'R']"]
    assert contracts.validate(contracts.APPLICATION_V1, {"id": "1"})[0] == "$.id: expected integer, got str"


def test_openapi_documents_exist_per_version(client):
    assert "/api/v2/applications/{id}/adjudicate" in client.get("/api/v2/openapi.json").json()["paths"]
    assert "/api/v2/applications/{id}/adjudicate" not in client.get("/api/v1/openapi.json").json()["paths"]
    assert client.get("/api/v9/openapi.json").status_code == 404
