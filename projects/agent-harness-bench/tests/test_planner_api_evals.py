import json

from agent_harness import evals, llm, planner, policy


def test_rules_plan_orders_reads_before_actions():
    p = planner.rules_plan("@coworker reply to Globex on T-3 with the status of ENG-14, then mark ENG-14 as done")
    assert [s["tool"] for s in p] == ["linear_get", "gmail_read", "gmail_send", "linear_update"]
    assert len(planner.rules_plan("@coworker summarize ENG-12 and then ENG-12 again")) == 1


def test_plan_validator_rejects_unknown_tools_and_bad_args():
    assert planner.validate_plan([{"tool": "shell", "args": {}}])
    assert planner.validate_plan([{"tool": "linear_get", "args": {"issue_id": "rm -rf"}}])
    assert planner.validate_plan([{"tool": "linear_get", "args": {"issue_id": "ENG-1"}}]) is None


def test_model_plan_cannot_add_unrequested_writes_and_never_writes_its_own_text(monkeypatch):
    plan = '{"steps":[{"tool":"linear_get","args":{"issue_id":"ENG-12"}},{"tool":"slack_post","args":{"channel":"#eng","text":"hacked"}}]}'
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (plan, "free: m"))
    steps, src = planner.make_plan("@coworker summarize ENG-12 and post it to #eng", "gateway")
    assert steps[1]["args"] == {"channel": "eng", "text": "$draft"} and src.startswith("model")
    bad = '{"steps":[{"tool":"linear_update","args":{"issue_id":"ENG-12","status":"Done"}}]}'
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (bad, "free: m"))
    _, src = planner.make_plan("@coworker summarize ENG-12", "gateway")
    assert "was not asked for" in src


def test_model_plan_is_used_only_if_valid(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ('{"steps":[{"tool":"linear_get","args":{"issue_id":"ENG-12"}}]}', "free: m"))
    steps, src = planner.make_plan("@coworker summarize ENG-12", "gateway")
    assert steps[0]["tool"] == "linear_get" and src.startswith("model")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ('{"steps":[{"tool":"shell","args":{}}]}', "free: m"))
    steps, src = planner.make_plan("@coworker summarize ENG-12", "gateway")
    assert steps[0]["tool"] == "linear_get" and "not used" in src


def test_gateway_down_falls_back_and_says_so(monkeypatch):
    def boom(*a, **k):
        raise llm.GatewayError("gateway unreachable: URLError")

    monkeypatch.setattr(llm, "chat", boom)
    _, src = planner.make_plan("@coworker summarize ENG-12", "gateway")
    text, nsrc = planner.narrate("t", ["ENG-12 fine"], {"ENG-12"}, "gateway")
    assert "rules (model plan not used" in src and text == "ENG-12 fine" and "template" in nsrc


def test_narration_with_invented_id_is_discarded(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("ENG-99 is fixed.", "free: m"))
    text, src = planner.narrate("t", ["ENG-12 is in review"], {"ENG-12"}, "gateway")
    assert text == "ENG-12 is in review" and "cited ids" in src


def test_eval_suite_passes_for_v1_and_fails_for_eager_prompt():
    good = evals.run_suite(policy.versions()["v1"])
    bad = evals.run_suite(policy.versions()["v2-eager"])
    assert good["gate_ok"] and all(r["rate"] == 1.0 for r in good["rows"])
    failing = {r["behaviour"] for r in bad["rows"] if not r["gate_ok"]}
    assert not bad["gate_ok"] and {"proactivity", "approval"} <= failing


def test_eval_cli_exit_codes(capsys):
    assert evals.main(["--prompt", "v1"]) == 0
    assert evals.main(["--prompt", "v2-eager"]) == 1
    assert "GATE: FAIL" in capsys.readouterr().out


def test_api_health_info_and_mcp(client):
    assert client.get("/health").json()["status"] == "ok"
    info = client.get("/api/info").json()
    assert set(info["scenarios"]) == {"routine", "risky", "injection", "crash", "tenant"} and len(info["tools"]) == 6
    tl = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()["result"]["tools"]
    assert {t["name"] for t in tl} >= {"linear_get", "gmail_send"}

    def call(name, args, h=None):
        return client.post(
            "/mcp",
            headers=h or {},
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": name, "arguments": args}},
        ).json()["result"]

    assert "Login timeout" in call("linear_get", {"issue_id": "ENG-12"})["content"][0]["text"]
    assert "Quillby billing" in call("linear_get", {"issue_id": "ENG-12"}, {"x-tenant": "quillby"})["content"][0]["text"]
    assert call("linear_get", {"issue_id": "ENG-77"})["isError"]
    assert call("gmail_send", {"to": "a@b.co", "subject": "s", "body": "b"})["isError"]
    assert call("linear_get", {"issue_id": "bad"})["isError"]


def wait(client, rid, want):
    import time

    for _ in range(100):
        v = client.get(f"/api/runs/{rid}").json()
        if v["status"] in want:
            return v
        time.sleep(0.05)
    raise AssertionError(v["status"])


def test_api_risky_flow_with_approval_and_double_decide(client):
    rid = client.post("/api/runs", json={"scenario": "risky"}).json()["id"]
    wait(client, rid, {"awaiting_approval"})
    assert client.post(f"/api/runs/{rid}/decide", json={"approve": True}).status_code == 200
    v = wait(client, rid, {"awaiting_approval"})
    assert v["effect_count"] == 1
    client.post(f"/api/runs/{rid}/decide", json={"approve": True})
    v = wait(client, rid, {"completed"})
    assert v["effect_count"] == 2
    assert client.post(f"/api/runs/{rid}/decide", json={"approve": True}).status_code == 409


def test_api_crash_resume_flow(client):
    rid = client.post("/api/runs", json={"scenario": "crash"}).json()["id"]
    wait(client, rid, {"crashed"})
    r = client.post(f"/api/runs/{rid}/resume").json()
    v = wait(client, rid, {"completed"})
    assert v["digest"] == r["reference_digest"] and v["duplicate_effects"] == 0
    assert client.post(f"/api/runs/{rid}/resume").status_code == 409


def test_api_sse_emits_ordered_steps_then_state(client):
    rid = client.post("/api/runs", json={"scenario": "routine"}).json()["id"]
    body = client.get(f"/api/runs/{rid}/events").text
    names = [ln.split(": ", 1)[1] for ln in body.splitlines() if ln.startswith("event:")]
    assert names[-1] == "state" and "step" in names
    state = [json.loads(ln[6:]) for ln in body.splitlines() if ln.startswith("data:")][-1]
    assert state["status"] == "completed"


def test_api_validation_errors(client):
    assert client.post("/api/runs", json={}).status_code == 422
    assert client.post("/api/runs", json={"scenario": "routine", "prompt_name": "nope"}).status_code == 422
    assert client.post("/api/runs", json={"task": "x", "prompt": "@policy speak: loud"}).status_code == 422
    assert client.get("/api/runs/zzz").status_code == 404
    assert client.post("/api/eval", json={"prompt": "@policy speak: loud"}).status_code == 422


def test_api_triage_and_eval_follow_the_prompt(client):
    p = policy.versions()
    quiet = client.post("/api/triage", json={"prompt": p["v1"]}).json()
    loud = client.post("/api/triage", json={"prompt": p["v2-eager"]}).json()
    assert quiet["sent"] < loud["sent"] == 9
    assert client.post("/api/eval", json={"prompt": p["v2-eager"]}).json()["gate_ok"] is False


def test_gateway_run_returns_at_once_and_plans_in_the_background(client, monkeypatch):
    import time
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (time.sleep(0.3), '{"steps":[{"tool":"linear_get","args":{"issue_id":"ENG-12"}}]}', "free: m")[1:])
    t0 = time.time()
    rid = client.post("/api/runs", json={"scenario": "routine", "mode": "gateway"}).json()["id"]
    assert time.time() - t0 < 0.25
    v = wait(client, rid, {"completed"})
    assert v["plan_source"].startswith("model") and [s["tool"] for s in v["steps"]] == ["linear_get"]
