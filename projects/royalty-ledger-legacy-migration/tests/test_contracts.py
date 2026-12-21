from royalty_ledger import contracts


def test_live_responses_match_the_published_schemas(allocated):
    out = allocated.get("/api/contract-check").json()
    assert out["all_valid"] is True and len(out["checked"]) == 6


def test_v1_is_deprecated_and_points_to_v2(allocated):
    r = allocated.get("/api/v1/statements")
    assert r.headers["Deprecation"] == "true" and "Sunset" in r.headers
    assert "/api/v2/statements" in r.headers["Link"]
    assert "Deprecation" not in allocated.get("/api/v2/statements")


def test_v2_cursor_paging_walks_every_line_once(allocated):
    seen, cursor = [], 0
    while cursor is not None:
        page = allocated.get(f"/api/v2/statements?limit=4&cursor={cursor}").json()
        seen += [i["id"] for i in page["items"]]
        cursor = page["next_cursor"]
    assert len(seen) == len(set(seen)) and len(seen) > 4


def test_v2_error_shape(allocated):
    assert allocated.get("/api/v2/statements/0").json()["error"]["code"] == "not_found"
    assert allocated.get("/api/v2/statements?limit=x").status_code == 400


def test_the_validator_rejects_a_broken_payload():
    bad = {"id": "1", "owner": "O1", "period": "2026-07", "amount": {"cents": 5}, "status": "paid",
           "usage_count": 1, "run": {"id": 1, "rule_version": "r3", "stale": False}}
    errors = contracts.validate(contracts.STATEMENT_V2, bad)
    assert any("$.id" in e for e in errors) and any("currency" in e for e in errors)


def test_openapi_documents_exist():
    assert set(contracts.openapi("v2")["paths"]) == {"/api/v2/statements", "/api/v2/statements/{id}"}
