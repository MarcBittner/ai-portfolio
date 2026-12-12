def post(client, room, user, kind="clap", event=None, **kw):
    return client.post(f"/api/rooms/{room}/reactions", json={"user_id": user, "kind": kind, "event_id": event, **kw})


def test_health_and_rooms(client):
    assert client.get("/health").json()["status"] == "ok"
    rooms = {r["id"]: r for r in client.get("/api/rooms").json()["rooms"]}
    assert rooms["open-mic"]["reactions"] > 2500 and "live-now" in rooms


def test_reaction_is_idempotent_and_retry_is_free(client, clock):
    first = post(client, "live-now", "ann", event="e1")
    assert first.status_code == 200 and first.json()["status"] == "accepted"
    for _ in range(30):
        again = post(client, "live-now", "ann", event="e1")
        assert again.json()["status"] == "duplicate"
    assert client.get("/api/ops").json()["accepted"] == 1
    assert post(client, "live-now", "ann", event="e2").status_code == 200


def test_idempotency_key_header_wins(client):
    h = {"Idempotency-Key": "k1"}
    a = client.post("/api/rooms/live-now/reactions", json={"user_id": "bo", "kind": "fire"}, headers=h)
    b = client.post("/api/rooms/live-now/reactions", json={"user_id": "bo", "kind": "fire"}, headers=h)
    assert a.json()["status"] == "accepted" and b.json()["status"] == "duplicate"
    assert client.post("/api/rooms/live-now/reactions", json={"user_id": "bo", "kind": "fire"}).status_code == 422


def test_rate_limit_per_user_per_room(client, clock):
    codes = [post(client, "live-now", "cy", event=f"x{i}").status_code for i in range(14)]
    assert codes[:10] == [200] * 10 and set(codes[10:]) == {429}
    limited = post(client, "live-now", "cy", event="x99")
    assert limited.headers["retry-after"] == "1" and limited.json()["status"] == "rate_limited"
    assert post(client, "live-now", "dee", event="y0").status_code == 200
    assert post(client, "open-mic", "cy", event="z0", offset_ms=1000).status_code == 200
    clock.t += 1.0
    assert post(client, "live-now", "cy", event="x100").status_code == 200


def test_validation_and_unknown_room(client):
    assert post(client, "nope", "u", event="a").status_code == 404
    assert post(client, "live-now", "u", kind="boo", event="a").status_code == 422
    assert post(client, "open-mic", "u", event="a", offset_ms=99_999_999).status_code == 422


def test_replay_suggests_the_three_scripted_moments(client):
    r = client.get("/api/rooms/open-mic/replay").json()
    peaks = sorted(c["peak_s"] for c in r["suggested"])
    assert len(peaks) == 3
    for got, want in zip(peaks, (250, 750, 1265), strict=True):
        assert abs(got - want) <= 20
    assert sum(r["kinds"].values()) > 2500


def test_clip_markers(client):
    ok = client.post("/api/rooms/open-mic/clips", json={"user_id": "ann", "start_s": 240, "end_s": 270, "label": "joke"})
    assert ok.status_code == 200 and ok.json()["label"] == "joke"
    assert client.post("/api/rooms/open-mic/clips", json={"user_id": "a", "start_s": 10, "end_s": 5}).status_code == 422
    assert client.post("/api/rooms/open-mic/clips", json={"user_id": "a", "start_s": 0, "end_s": 600}).status_code == 422
    assert [c["label"] for c in client.get("/api/rooms/open-mic/replay").json()["clips"]] == ["joke"]


def test_fanout_endpoint_bounds(client):
    assert client.get("/api/fanout?listeners=50000&reactions_per_s=80").json()["reduction"] > 5
    assert client.get("/api/fanout?listeners=0").status_code == 422


def test_experiment_readout_scenarios(client):
    lift = client.get("/api/experiment?scenario=lift").json()
    assert lift["srm_ok"] and lift["verdict"].startswith("ship") and lift["metrics"][0]["significant"]
    srm = client.get("/api/experiment?scenario=srm").json()
    assert not srm["srm_ok"] and srm["verdict"].startswith("do not read")
    assert client.get("/api/experiment?scenario=nope").status_code == 422


def test_websocket_receives_coalesced_ticks(client):
    with client.websocket_connect("/ws/rooms/live-now") as ws:
        for i in range(5):
            post(client, "live-now", f"w{i}", kind="laugh", event=f"w{i}")
        msg = ws.receive_json()
        assert msg["type"] == "tick" and msg["counts"]["laugh"] >= 1


def test_eval_endpoint(client):
    r = client.get("/api/eval").json()
    assert r["fp_pass"] and r["power_pass"] and r["srm_pass"]
