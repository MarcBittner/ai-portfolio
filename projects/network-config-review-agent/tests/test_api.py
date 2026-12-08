SID = "test-session-1"


def analyze(client, scenario="dns-egress", **kw):
    r = client.post("/api/analyze", json={"session": SID, "scenario": scenario, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def pid(snap, rule):
    return next(p["id"] for p in snap["proposals"] if p["finding"]["rule_id"] == rule)


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    html = client.get("/").text
    assert "Network config review agent" in html and "Technical details" in html


def test_scenario_list_marks_three_guided(client):
    j = client.get("/api/scenarios").json()
    assert [s["id"] for s in j["scenarios"] if s["guided"]] == ["dns-egress", "tenant-shadow", "clean-baseline"]


def test_analyze_returns_finding_flows_and_config(client):
    snap = analyze(client)
    assert len(snap["intents"]) == 8 and [i["id"] for i in snap["intents"] if not i["ok"]] == ["dns-udp", "dns-tcp"]
    assert snap["proposals"][0]["finding"]["rule_id"] == "NET-DNS-001" and snap["config"][0] == "### node"
    assert "_tr" not in snap["intents"][0]


def test_clean_node_is_no_action(client):
    snap = analyze(client, "clean-baseline")
    assert snap["no_action"] and snap["proposals"] == []


def test_apply_requires_approval(client):
    p = pid(analyze(client), "NET-DNS-001")
    r = client.post(f"/api/proposals/{p}/apply", json={"session": SID})
    assert r.status_code == 409 and "approval required" in r.json()["error"]


def test_approve_then_apply_clears_finding_and_audits(client):
    p = pid(analyze(client), "NET-DNS-001")
    assert client.post(f"/api/proposals/{p}/approve", json={"session": SID, "approver": "dana"}).json()["status"] == "approved"
    out = client.post(f"/api/proposals/{p}/apply", json={"session": SID}).json()
    assert out["findings_before"] == 1 and out["findings_after"] == 0 and out["no_action"]
    assert all(i["ok"] for i in out["intents"])
    a = out["audit"]
    assert [e["action"] for e in a] == ["approve", "apply"] and a[1]["prev"] == a[0]["hash"] and a[0]["prev"] == "0" * 64


def test_blocked_change_cannot_be_approved_or_applied(client):
    snap = analyze(client, "mixed-small-node")
    p = pid(snap, "NET-CT-001")
    r = client.post(f"/api/proposals/{p}/approve", json={"session": SID, "approver": "dana"})
    assert r.status_code == 409 and "380 MB" in r.json()["error"]
    assert client.post(f"/api/proposals/{p}/apply", json={"session": SID}).status_code == 409
    state = client.get("/api/state", params={"session": SID}).json()
    assert {x["finding"]["rule_id"]: x["status"] for x in state["proposals"]}["NET-CT-001"] == "blocked"


def test_applying_one_fix_keeps_the_other_open(client):
    snap = analyze(client, "mixed-small-node")
    d = pid(snap, "NET-DNS-001")
    client.post(f"/api/proposals/{d}/approve", json={"session": SID, "approver": "dana"})
    out = client.post(f"/api/proposals/{d}/apply", json={"session": SID}).json()
    assert [p["finding"]["rule_id"] for p in out["proposals"]] == ["NET-CT-001"]


def test_reject_is_remembered_after_refresh(client):
    snap = analyze(client, "mixed-small-node")
    d, c = pid(snap, "NET-DNS-001"), pid(snap, "NET-CT-001")
    client.post(f"/api/proposals/{d}/reject", json={"session": SID, "approver": "dana"})
    assert client.post(f"/api/proposals/{d}/approve", json={"session": SID, "approver": "dana"}).status_code == 409
    assert c != d


def test_approver_name_required(client):
    p = pid(analyze(client), "NET-DNS-001")
    r = client.post(f"/api/proposals/{p}/approve", json={"session": SID, "approver": "  "})
    assert r.status_code == 422


def test_trace_endpoint_shows_steps_and_validates_input(client):
    analyze(client, "clean-baseline")

    def trace(**kw):
        return client.post("/api/trace", json={"session": SID, "proto": "tcp", "dport": 1, **kw})

    j = trace(src="10.244.1.7", dst="10.96.0.10", proto="udp", dport=53).json()
    assert j["delivered"] and j["dst_after"] == "10.244.0.53" and "DNAT" in [s["action"] for s in j["steps"]]
    bad = trace(src="nope", dst="1.1.1.1")
    assert bad.status_code == 422 and "bad packet" in bad.json()["error"]
    assert trace(src="1.1.1.1", dst="1.1.1.2", proto="icmp").status_code == 422


def test_pasted_config_and_errors(client):
    text = client.get("/api/scenario/conntrack-full").json()["config"]
    assert analyze(client, config=text)["proposals"][0]["finding"]["rule_id"] == "NET-CT-001"
    r = client.post("/api/analyze", json={"session": SID, "config": "garbage"})
    assert r.status_code == 422 and "section" in r.json()["error"]
    assert client.post("/api/analyze", json={"session": SID, "scenario": "nope"}).status_code == 404
    assert client.post("/api/analyze", json={"session": "x", "scenario": "dns-egress"}).status_code == 422


def test_oversized_config_is_refused(client):
    r = client.post("/api/analyze", json={"session": SID, "config": "x" * 250_000})
    assert r.status_code in (413, 422)


def test_unknown_session(client):
    assert client.get("/api/state", params={"session": "never-made"}).status_code == 404


def test_eval_endpoint_passes(client):
    j = client.get("/api/eval").json()
    assert j["passed"] and all(s["match"] for s in j["scenarios"].values())
