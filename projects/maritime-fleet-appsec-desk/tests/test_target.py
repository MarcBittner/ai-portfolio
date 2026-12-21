from mfad import target as tm

ALPHA = {"Authorization": "Bearer tok-alpha"}
BETA = {"Authorization": "Bearer tok-beta"}
EDGE = {"Authorization": "Bearer tok-edge-101"}
ADMIN = {"Authorization": "Bearer tok-admin"}
JSON = {"Content-Type": "application/json"}


def t():
    return tm.Target()


def test_route_matching():
    assert tm.route_matches("GET", "/health") and tm.route_matches("GET", "/voyages/VY-1001")
    assert tm.route_matches("POST", "/fleet/commands") and tm.route_matches("POST", "/webhooks/ais")
    assert not tm.route_matches("PUT", "/health") and not tm.route_matches("GET", "/nope")


def test_authentication_required_on_object_routes():
    assert t().handle("GET", "/voyages/VY-1001")["status"] == 401
    assert t().handle("GET", "/voyages/VY-1001", ALPHA)["status"] == 200
    assert t().handle("GET", "/admin/users")["status"] == 401
    assert t().handle("GET", "/admin/users", ALPHA)["status"] == 403
    assert t().handle("GET", "/admin/users", ADMIN)["status"] == 200


def test_cross_fleet_voyage_read_and_vessel_refusal():
    assert t().handle("GET", "/voyages/VY-2001", ALPHA)["body"]["voyage"]["fleet"] == "beta"
    assert t().handle("GET", "/vessels/V-201", ALPHA)["status"] == 403
    assert t().handle("GET", "/vessels/V-101", ALPHA)["status"] == 200


def test_search_injection_and_benign():
    inj = t().handle("GET", "/voyages/search?q=%27%20OR%20%271%27%3D%271", ALPHA)["body"]["rows"]
    assert any(r["fleet"] == "beta" for r in inj)
    benign = t().handle("GET", "/voyages/search?q=Rotterdam", ALPHA)["body"]["rows"]
    assert benign and all(r["fleet"] == "alpha" for r in benign)


def test_export_traversal_and_normal():
    bad = t().handle("GET", "/voyages/export?file=../../etc/fleet-agent.env", ALPHA)
    assert bad["status"] == 200 and "FLEET_TOKEN=" in bad["body"]["content"]
    ok = t().handle("GET", "/voyages/export?file=plan.txt", ALPHA)
    assert ok["status"] == 200 and "route plan" in ok["body"]["content"]
    assert t().handle("GET", "/voyages/export?file=nope.txt", ALPHA)["status"] == 404


def test_notify_ssrf_and_partner():
    meta = t().handle("POST", "/commands/notify", {**ALPHA, **JSON},
                      {"callback_url": "http://169.254.169.254/latest/meta-data/"})
    assert "fake_credentials" in meta["body"]["body"]
    partner = t().handle("POST", "/commands/notify", {**ALPHA, **JSON},
                         {"callback_url": "https://status.partner.example/health"})
    assert partner["body"]["body"] == {"status": "ok"}


def test_command_cross_fleet_and_replay():
    body = {"vessel_id": "V-201", "action": "restart_agent", "nonce": "n1", "signature": "sig1"}
    assert t().handle("POST", "/fleet/commands", {**ALPHA, **JSON}, body)["status"] == 200
    assert t().handle("POST", "/fleet/commands", {**EDGE, **JSON}, body)["status"] == 403
    tt = t()
    replay = {"vessel_id": "V-101", "action": "restart_agent", "nonce": "n2", "signature": "sig2", "expires": "2020-01-01"}
    a = tt.handle("POST", "/fleet/commands", {**ALPHA, **JSON}, replay)
    b = tt.handle("POST", "/fleet/commands", {**ALPHA, **JSON}, replay)
    assert a["status"] == b["status"] == 200 and a["body"]["id"] != b["body"]["id"]
    assert len(tt.commands) == 2
    assert tt.handle("POST", "/fleet/commands", {**ALPHA, **JSON}, {"vessel_id": "V-101"})["status"] == 400


def test_import_pickle_versus_json():
    payload = b"\x80\x04c os\nsystem"
    assert t().handle("POST", "/telemetry/import", {**ALPHA, "Content-Type": "application/python-pickle"}, payload)["body"]["deserializer"] == "pickle"
    assert t().handle("POST", "/telemetry/import", {**ALPHA, **JSON}, payload)["status"] == 400
    assert t().handle("POST", "/telemetry/import", {**ALPHA, **JSON}, b'[1, 2]')["body"]["objects"] == 2


def test_debug_and_webhook():
    assert "signing_key_fingerprint" in t().handle("GET", "/debug/config")["body"]
    assert t().handle("POST", "/webhooks/ais", {}, {})["status"] == 401
    assert t().handle("POST", "/webhooks/ais", {"X-AIS-Signature": tm.AIS_WEBHOOK_SIGNATURE}, {})["status"] == 200
    assert t().handle("GET", "/health")["body"] == {"ok": True}
