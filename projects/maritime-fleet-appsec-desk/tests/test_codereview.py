from mfad import codereview, samples

API = "services/voyage_plan/api.py"
RELAY = "services/fleet_command/relay.py"
INGEST = "services/telemetry_ingest/ingest.py"
EDGE = "edge_agent/sync.py"

EXPECTED = {
    ("sql_injection", API, samples.line_of(API, 'return {"rows": conn.execute(sql).fetchall()}')),
    ("path_traversal", API, samples.line_of(API, "return FileResponse(path)")),
    ("missing_object_authz", API, samples.line_of(API, 'row = conn.execute("SELECT id, fleet, name, route')),
    ("ssrf", RELAY, samples.line_of(RELAY, "resp = requests.post(url")),
    ("command_injection", RELAY, samples.line_of(RELAY, "result = subprocess.run(cmd, shell=True")),
    ("broken_jwt", RELAY, samples.line_of(RELAY, "return jwt.decode(token")),
    ("hardcoded_secret", RELAY, samples.line_of(RELAY, "SIGNING_KEY = ")),
    ("secret_in_log", RELAY, samples.line_of(RELAY, 'logger.info("relay headers')),
    ("unsafe_deserialization", INGEST, samples.line_of(INGEST, "batch = pickle.loads(body)")),
    ("tls_verify_off", EDGE, samples.line_of(EDGE, "verify=False")),
}


def got():
    return {(f["class"], f["file"], f["line"]) for f in codereview.review()["findings"]}


def classes(src, file):
    return {h["class"] for h in codereview._hits(src, file)}


def test_seeded_review_matches_expected():
    r = codereview.review()
    assert got() == EXPECTED
    assert r["counts"]["findings"] == 10 and r["counts"]["files"] == 4
    assert r["counts"]["by_severity"] == {"Critical": 2, "High": 5, "Medium": 3}
    assert [f["id"] for f in r["findings"]][:1] == ["WB-01"]


def test_findings_sorted_by_score_and_carry_evidence_and_fix():
    fs = codereview.review()["findings"]
    assert [float(f["score"]) for f in fs] == sorted((float(f["score"]) for f in fs), reverse=True)
    for f in fs:
        assert f["evidence"] and f["why"] and f["fix"] and f["cwe"].startswith("CWE-")
        assert f["owasp"] and f["asset"] and f["cvss"].startswith("CVSS:3.1/")


def test_cleared_lookalikes_are_not_findings():
    r = codereview.review()
    assert len(r["cleared"]) == 6
    cleared = {(c["file"], c["line"], c["class"]) for c in r["cleared"]}
    assert not (cleared & EXPECTED)
    reasons = " ".join(c["reason"] for c in r["cleared"])
    assert "module constant" in reasons and "bound parameter" in reasons and "constant argument list" in reasons
    assert "authorize_fleet" in reasons and "liveness" in reasons and "local spool" in reasons


def test_sql_injection_mutation():
    src = samples.SOURCE_REPO[API]
    safe = src.replace('sql = "SELECT id, fleet, name FROM voyages WHERE name LIKE \'%" + q + "%\'"',
                       'sql = "SELECT id, fleet, name FROM voyages WHERE name LIKE ?"').replace(
        "conn.execute(sql)", "conn.execute(sql, (f'%{q}%',))")
    assert "sql_injection" not in classes(safe, API)
    injected = src.replace('sql = "SELECT id, fleet, name FROM voyages WHERE name LIKE \'%" + q + "%\'"',
                           'sql = f"SELECT id, fleet, name FROM voyages WHERE name LIKE \'%{q}%\'"')
    assert "sql_injection" in classes(injected, API)


def test_path_traversal_mutation():
    src = samples.SOURCE_REPO[API]
    safe = src.replace('name = request.query_params.get("file", "plan.txt")', 'name = "plan.txt"')
    assert "path_traversal" not in classes(safe, API)


def test_missing_object_authz_mutation():
    src = samples.SOURCE_REPO[API]
    fixed = src.replace("def get_voyage(voyage_id: str, request: Request):\n    conn = connect()",
                        "def get_voyage(voyage_id: str, request: Request):\n    authorize_fleet(request.state.caller, voyage_id)\n    conn = connect()")
    assert "missing_object_authz" not in classes(fixed, API)


def test_ssrf_mutation():
    src = samples.SOURCE_REPO[RELAY]
    safe = src.replace('resp = requests.post(url, json={"event": "command-queued"}, timeout=5)',
                       'resp = requests.post("https://status.partner.example/health", json={}, timeout=5)')
    assert "ssrf" not in classes(safe, RELAY)


def test_command_injection_mutation():
    src = samples.SOURCE_REPO[RELAY]
    safe = src.replace("result = subprocess.run(cmd, shell=True, capture_output=True)",
                       'result = subprocess.run(["date", "-u"], shell=False, capture_output=True)')
    assert "command_injection" not in classes(safe, RELAY)


def test_unsafe_deserialization_mutation():
    src = samples.SOURCE_REPO[INGEST]
    safe = src.replace("batch = pickle.loads(body)", "batch = json.loads(body)")
    assert "unsafe_deserialization" not in classes(safe, INGEST)


def test_broken_jwt_mutation():
    src = samples.SOURCE_REPO[RELAY]
    safe = src.replace('options={"verify_signature": False, "algorithms": ["none"]}',
                       'options={"verify_aud": True}, algorithms=["RS256"]')
    assert "broken_jwt" not in classes(safe, RELAY)


def test_tls_and_secret_and_log_mutations():
    edge = samples.SOURCE_REPO[EDGE].replace("verify=False", "verify=DEVICE_CA_BUNDLE")
    assert "tls_verify_off" not in classes(edge, EDGE)
    relay = samples.SOURCE_REPO[RELAY].replace('SIGNING_KEY = "fleet_live_7bc4e0a1d9f24c83b6aa0d6f1e2c9b40"',
                                             'SIGNING_KEY = "your_placeholder_value_here"')
    assert "hardcoded_secret" not in classes(relay, RELAY)
    logged = samples.SOURCE_REPO[RELAY].replace('logger.info("relay headers: %s", headers.get("Authorization"))',
                                                'logger.info("relay request received")')
    assert "secret_in_log" not in classes(logged, RELAY)


def test_new_tainted_sink_is_found():
    extra = '''

@app.get("/debug/fetch")
def fetch_remote(request: Request):
    target = request.query_params.get("u")
    return requests.get(target)
'''
    hits = codereview._hits(samples.SOURCE_REPO[API] + extra, API)
    assert any(h["class"] == "ssrf" for h in hits)


def test_taint_propagates_through_assignments():
    src = samples.SOURCE_REPO[API]
    hits = codereview._hits(src, API)
    sql = next(h for h in hits if h["class"] == "sql_injection")
    assert len(sql["via"]) >= 2  # q -> sql -> execute
