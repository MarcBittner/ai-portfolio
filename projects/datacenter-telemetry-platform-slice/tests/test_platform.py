import json
import re

import pytest
from fastapi.testclient import TestClient

from dtp import auth, data, ingest, model, repo, tools
from dtp.api import DB, app

c = TestClient(app)
T = list(data.TENANTS)


def hdr(tenant=T[0], scope="read"):
    return {"authorization": "Bearer " + auth.issue(tenant, scope)}


def test_health_and_index():
    assert c.get("/health").json() == {"ok": True}
    assert "telemetry platform slice" in c.get("/").text


def test_all_sql_filters_on_tenant():
    for name, sql in repo.SQL.items():
        assert "tenant_id" in sql, name


def test_scope_is_only_way_tenant_enters_queries():
    s = repo.Scope(DB, T[0])
    foreign = next(r[0] for r in repo.Scope(DB, T[1]).assets())
    assert s.asset(foreign) is None
    assert not ({r[0] for r in s.assets()} & {r[0] for r in repo.Scope(DB, T[1]).assets()})


def test_no_token_and_forged_token():
    assert c.get("/v2/assets").status_code == 401
    forged = auth.issue(T[0]).rsplit(".", 1)[0] + ".AAAA"
    assert c.get("/v2/assets", headers={"authorization": "Bearer " + forged}).status_code == 401
    assert c.get("/v2/assets", headers={"authorization": "Bearer " + auth.issue(T[0], ttl=-5)}).status_code == 401


def test_body_and_header_cannot_choose_tenant():
    foreign = next(r[0] for r in repo.Scope(DB, T[1]).assets() if r[2] == "rack")
    r = c.get(f"/v2/assets/{foreign}", headers={**hdr(T[0]), "x-tenant-id": T[1]})
    assert r.status_code == 404
    assert r.json() == c.get("/v2/assets/does-not-exist", headers=hdr(T[0])).json()


def test_v1_is_a_projection_of_v2_and_compatible():
    a1 = c.get("/v1/assets", headers=hdr()).json()["assets"]
    a2 = c.get("/v2/assets", headers=hdr()).json()["assets"]
    assert len(a1) == len(a2) and set(a1[0]) == {"id", "name", "kind", "site"}
    assert c.get("/v2/model", headers=hdr()).json()["v1_clients_broken_by_v2"] == 0


def test_compat_check_detects_a_breaking_change():
    v2 = {"id": "x", "name": "n", "type": "rack", "path": ["s", "x"]}
    assert model.compatible({"id": "x", "name": "n", "kind": "rack", "site": "s"}, v2) == []
    assert model.compatible({"id": "x", "name": "n", "kind": "hall", "site": "s"}, v2) == ["kind"]


def test_hierarchy_path():
    a = c.get("/v2/assets/site-00-h0-r1", headers=hdr()).json()
    assert a["path"] == ["site-00", "site-00-h0", "site-00-h0-r1"]
    assert {p["metric"] for p in a["points"]} == {"temp_c", "power_kw", "humidity_pct"}


def test_plan_choice_and_rollup_matches_raw():
    s = repo.Scope(DB, T[0])
    pid = "site-00-h0-r1.temp_c"
    _, end = repo.window()
    assert s.series(pid, end - 3600, end)["plan"] == "raw"
    long = s.series(pid, end - 72 * 3600, end)
    assert long["plan"] == "rollup" and len(long["rows"]) == 72
    raw = s.series(pid, end - 72 * 3600, end, "raw")["rows"]
    first = [r["value"] for r in raw if r["ts"] < raw[0]["ts"] + 3600]
    assert long["rows"][0]["max"] == max(first)


def test_bench_reports_targets():
    b = c.get("/v2/bench", headers=hdr()).json()
    assert len(b["cases"]) == 3 and b["cases"][0]["plan"] == "raw" and b["cases"][1]["plan"] == "rollup"
    assert all("target_ms" in x for x in b["cases"])


def test_ingest_requires_write_scope():
    assert c.post("/v2/ingest", json={"readings": []}, headers=hdr()).status_code == 403


def test_ingest_contract():
    _, end = repo.window()
    pid = "site-00-h0-r0.temp_c"
    good = {"point_id": pid, "ts": end + 600, "value": 25.0, "unit": "C"}
    h = hdr(T[0], "write")
    assert c.post("/v2/ingest", json={"readings": [good]}, headers=h).json()["accepted"] == 1
    assert c.post("/v2/ingest", json={"readings": [good]}, headers=h).json()["duplicate"] == 1
    bad = [
        {"point_id": "nope", "ts": end, "value": 1, "unit": "C"},
        {**good, "unit": "F", "ts": end + 1},
        {**good, "ts": 4_000_000_000},
        {**good, "ts": "x"},
        {**good, "value": True},
    ]
    r = c.post("/v2/ingest", json={"readings": bad}, headers=h).json()
    assert r["rejected"] == 5 and set(r["reasons"]) == {
        "unknown_point",
        "unit_mismatch_expected_C",
        "timestamp_in_future",
        "malformed",
    }
    assert len(c.get("/v2/dead-letters", headers=hdr(T[0])).json()["dead_letters"]) >= 5
    assert c.get("/v2/dead-letters", headers=hdr(T[1])).json()["dead_letters"] == []


def test_ingest_cannot_write_into_another_tenant():
    r = ingest.ingest(repo.Scope(DB, T[0]), [{"point_id": "site-10-h0-r0.temp_c", "ts": repo.window()[1] + 5, "value": 1, "unit": "C"}])
    assert r["reasons"] == {"unknown_point": 1}


def test_tools_listed_and_called():
    names = {t["name"] for t in c.get("/v2/tools", headers=hdr()).json()["tools"]}
    assert names == {"list_assets", "latest_reading", "hottest_assets", "hall_power", "recent_events"}
    r = c.post("/v2/tools/call", json={"name": "list_assets", "arguments": {"type": "hall"}}, headers=hdr()).json()
    assert len(r["result"]["assets"]) == 4


def test_tool_refuses_foreign_asset():
    r = c.post(
        "/v2/tools/call",
        json={"name": "latest_reading", "arguments": {"asset_id": "site-10-h0-r1", "metric": "temp_c"}},
        headers=hdr(T[0]),
    )
    assert r.status_code == 404
    ok = c.post(
        "/v2/tools/call",
        json={"name": "latest_reading", "arguments": {"asset_id": "site-10-h0-r1", "metric": "temp_c"}},
        headers=hdr(T[1]),
    )
    assert ok.status_code == 200


@pytest.mark.parametrize(
    "q,tool",
    [
        ("Which racks ran hottest in the last 24 hours?", "hottest_assets"),
        ("What was the power draw by hall over the last 48 hours?", "hall_power"),
        ("Any warning events?", "recent_events"),
        ("Show the latest temperature reading for site-00-h0-r1", "latest_reading"),
        ("list the racks", "list_assets"),
    ],
)
def test_router(q, tool):
    assert tools.route(q)[0] == tool


def test_assistant_answer_matches_tool_output_and_unrouted_is_honest():
    r = c.post("/v2/assistant/ask", json={"question": "Which racks ran hottest in the last 24 hours?"}, headers=hdr()).json()
    top = r["result"]["top"][0]
    assert str(top["max"]) in r["answer"] and r["source"].startswith("templated")
    assert top["asset_id"].startswith("site-0")
    r2 = c.post("/v2/assistant/ask", json={"question": "tell me a joke"}, headers=hdr()).json()
    assert r2["routed"] is None


def test_injected_spike_is_found_in_peak_ranking():
    r = c.post(
        "/v2/tools/call",
        json={"name": "hottest_assets", "arguments": {"metric": "temp_c", "hours": 72, "limit": 1}},
        headers=hdr(),
    ).json()
    assert r["result"]["top"][0]["max"] > 30


def test_numbers_guard():
    assert tools.numbers_ok("peaked at 34.1", "peaked at 34.1 C")
    assert not tools.numbers_ok("peaked at 99", "peaked at 34.1 C")


def test_demo_checks_all_pass():
    r = c.get("/demo/checks").json()
    assert r["passed"] == r["total"] >= 10, json.dumps([x for x in r["checks"] if not x["pass"]])


def test_event_ids_hidden_across_tenants():
    ev = c.post("/v2/tools/call", json={"name": "recent_events", "arguments": {}}, headers=hdr(T[2])).json()["result"]["events"]
    assert all(re.match(r"site-2", e["asset_id"]) for e in ev)
