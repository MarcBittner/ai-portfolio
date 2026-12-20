from rolloutconsole import assistant, contract, flags, graph, guard

SDL = graph.SDL


def test_bucket_is_stable_and_rollout_only_grows_the_cohort():
    ids = [f"u{i}" for i in range(400)]
    assert [flags.bucket(i) for i in ids] == [flags.bucket(i) for i in ids]
    s = flags.Store()
    s.set_percent(10, "t")
    ten = {i for i in ids if s.evaluate(i)["enabled"]}
    s.set_percent(40, "t")
    forty = {i for i in ids if s.evaluate(i)["enabled"]}
    assert ten < forty and 0.3 < len(forty) / len(ids) < 0.5


def test_kill_switch_and_guardrail_halt_then_reset():
    s = flags.Store()
    s.set_percent(100, "t")
    for _ in range(4):
        s.record_latency(3000)
    assert not s.flag.halted
    s.record_latency(3000)
    assert s.flag.halted and "p95" in s.flag.halt_reason
    assert not s.evaluate("a")["enabled"]
    s.kill(False, "t")
    assert s.evaluate("a")["enabled"]
    assert any(a["actor"] == "guardrail" for a in s.audit)


def test_one_slow_answer_does_not_halt():
    s = flags.Store()
    for ms in [100, 120, 110, 90, 100, 130, 100, 105, 95, 100, 98, 110, 102, 99, 101, 100, 97, 103, 100, 3000]:
        s.record_latency(ms)
    assert not s.flag.halted


def test_redaction():
    out, found = guard.redact("mail me at a.b@x.com or call 512-555-0199, card 4111 1111 1111 1111")
    assert "x.com" not in out and "0199" not in out and "4111" not in out
    assert sorted(found) == ["card number", "email", "phone"]


def test_rate_limit_window():
    r = guard.RateLimiter(limit=2, window=10)
    assert r.allow("a", 0) and r.allow("a", 1) and not r.allow("a", 2)
    assert r.allow("a", 11) and r.allow("b", 2)


def test_contract_flags_removed_retyped_and_required_arg_but_allows_additions():
    old = "type Query { a(x: Int): T! }  type T { id: ID!  n: Int! }"
    new = "type Query { a(x: Int, y: Int!): T! }  type T { id: ID!  n: String!  extra: String }"
    d = contract.diff(old, new)
    assert any("T.n changed type" in b for b in d["breaking"])
    assert any("required argument" in b for b in d["breaking"])
    assert any("T.extra" in s for s in d["safe"])
    assert contract.diff(old, "type Query { a(x: Int): T! }  type T { id: ID! }")["breaking"] == ["T.n was removed"]
    assert contract.diff(SDL, SDL)["ok"]


def test_offline_answer_is_keyword_routed():
    assert "driest" in assistant.offline("what if it rains?")
    assert assistant.offline("zzz") == assistant.DEFAULT
