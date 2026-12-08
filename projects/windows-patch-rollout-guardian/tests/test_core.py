import json

from patchguard import drift, evaluate, fleet, osq, policy, triage

F = fleet.build_fleet()
BY = {d.id: d for d in F}


def test_console_overstates_health_in_broad_ring():
    rings = policy.evaluate(policy.DEFAULT, F)
    broad = rings[2]
    assert broad["reported_pct"] == 88.9 and broad["actual_pct"] == 50.0
    assert broad["decision"] == "halt"


def test_unverified_devices_count_against_a_ring():
    pilot = policy.evaluate(policy.DEFAULT, F)[1]
    assert pilot["unverified"] == 2 and pilot["decision"] == "hold"


def test_failed_ring_blocks_every_later_ring():
    rings = policy.evaluate(policy.DEFAULT, F)
    assert rings[0]["gate"] == "open"
    assert rings[2]["blocked_by"] == rings[3]["blocked_by"] == "ring1-pilot"
    assert rings[3]["decision"] == "scheduled"


def test_lowering_pilot_threshold_moves_the_block_to_broad_ring():
    p = json.loads(json.dumps(policy.DEFAULT))
    p["rings"][1]["min_success_pct"] = 80
    rings = policy.evaluate(p, F)
    assert rings[1]["decision"] == "healthy"
    assert rings[3]["blocked_by"] == "ring2-broad"


def test_policy_lint_rejects_unsafe_policies():
    p = json.loads(json.dumps(policy.DEFAULT))
    p["rings"][2]["offer_after_days"] = 2
    p["rings"][0]["min_success_pct"] = 99
    _, errs = policy.parse(json.dumps(p))
    assert any("increase" in e for e in errs) and any("lower success threshold" in e for e in errs)
    p = json.loads(json.dumps(policy.DEFAULT))
    p["rings"][0]["offer_after_days"] = 1
    assert policy.parse(json.dumps(p))[0] is None
    assert policy.parse("{not json")[0] is None


def test_classification():
    assert drift.classify(BY["WS-0042"], True) == "reboot-stuck"
    assert drift.classify(BY["WS-0048"], True) == "unverified"
    assert drift.classify(BY["WS-0065"], False) == "not-yet-due"
    assert drift.classify(BY["WS-0056"], True) == "security-drift"


def test_lint_rules():
    assert osq.lint("SELECT * FROM hosts")[0]["rule"] == "select-star"
    assert osq.lint("SELECT name FROM programs")[0]["rule"] == "unbounded-table"
    assert osq.lint("SELECT x FROM file WHERE path='C:\\\\'")[0]["rule"] == "expensive-table"
    assert osq.lint("DROP TABLE hosts")[0]["rule"] == "not-read-only"
    assert osq.lint("SELECT host FROM uptime WHERE days>1", interval=5)[0]["rule"] == "interval-too-short"
    assert osq.lint("SELECT host FROM uptime WHERE days > 14") == []


def test_query_run_flags_stale_hosts():
    db = fleet.to_sqlite(F)
    stale = {d.id for d in F if d.agent_seen_hours > fleet.STALE_HOURS}
    res = osq.run(db, "SELECT host, build FROM os_version WHERE build < '26100.3194'", stale, len(F))
    assert res["stale_rows"] == len(stale) == 5
    assert res["hosts_without_fresh_result"] == 5


def test_template_covers_guided_questions():
    for q in ("Which devices are behind the target build?", "Which machines have BitLocker off?"):
        sql = osq.question_to_sql(q, "offline")["sql"]
        assert sql and not osq.lint(sql)


def test_model_failure_falls_back_to_template_and_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = osq.question_to_sql("Which devices are behind the target build?", "llm")
    assert r["engine"] == "template" and "model unavailable" in r["note"]


def test_model_sql_rejected_by_linter(monkeypatch):
    monkeypatch.setattr(osq, "llm_sql", lambda q, v: ("SELECT * FROM os_version", "fallback", "x"))
    r = osq.question_to_sql("Which devices are behind the target build?", "llm")
    assert r["engine"] == "template" and "select-star" in r["note"]


def test_clusters_and_runbook():
    cl = {c["id"]: c for c in triage.clusters(F)}
    assert cl["0x800f0922"]["count"] == 6 and cl["0x800f0922"]["action"] == "free-disk"
    assert cl["agent-silent"]["count"] == 5
    assert triage.guard(triage.offline_update(cl["0x80070643"]), cl["0x80070643"]) == []


def test_guard_rejects_invented_content():
    c = {c["id"]: c for c in triage.clusters(F)}["0x800f0922"]
    assert triage.guard("WS-0001 failed.\nACTION: free-disk", c)
    assert triage.guard("fails 0x80070643\nACTION: free-disk", c)
    assert triage.guard("6 devices\nACTION: reimage", c)
    assert triage.guard("6 devices and 99 more\nACTION: free-disk", c)


def test_rejected_model_draft_uses_offline_text(monkeypatch):
    c = triage.clusters(F)[0]
    monkeypatch.setattr(triage.gateway, "chat", lambda *a, **k: ("WS-9999 broke\nACTION: nuke", "fallback", "lbl"))
    r = triage.narrative(c, "llm")
    assert r["source"] == "offline" and r["rejected"] and "ACTION: " + c["action"] in r["text"]


def test_eval_gate_passes_on_committed_baseline():
    assert evaluate.run()["gate"] == "pass"
