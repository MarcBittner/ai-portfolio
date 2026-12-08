from reconciler import cluster as cl
from reconciler import evaluate, intent, narrate, scenarios, sizing
from reconciler import reconcile as rc

BIG = dict(name="t", tenant="search", model="llama-3.1-70b", replicas=1, gpuType="H100-80G", tensorParallelSize=2, maxModelLen=32768,
           expectedConcurrency=20, avgContextTokens=4000)


def test_kv_math_matches_vllm_message():
    s = sizing.size("llama-3.1-70b", "H100-80G", 2, 32768, 0.9, "none", 20, 4000)
    assert not s["fits"] and "larger than the maximum number of tokens" in s["error"]
    assert sizing.kv_bytes_per_token("llama-3.1-70b", "none") == 327680
    assert sizing.kv_bytes_per_token("llama-3.1-70b", "fp8") == 163840


def test_weights_do_not_fit_on_one_gpu():
    s = sizing.size("llama-3.1-70b", "H100-80G", 1, 8192, 0.9, "none", 1, 1000)
    assert not s["fits"] and "weights" in s["error"]


def test_a100_has_no_fp8():
    assert "fp8" in sizing.size("llama-3.1-8b", "A100-80G", 1, 4096, 0.9, "fp8", 1, 1000)["error"]


def test_validate_rejects_bad_spec():
    assert rc.validate(rc.normalise({**BIG, "model": "gpt-9", "replicas": 40, "tenant": "nobody"}))


def test_gang_scheduling_needs_one_node():
    p = rc.plan(cl.build(), scenarios.build("no_capacity")["spec"])
    assert p["code"] == "no_capacity" and "largest hole 5" in p["reason"]


def test_quota_blocks_before_placement():
    p = rc.plan(cl.build(), scenarios.build("quota")["spec"])
    assert p["code"] == "quota" and "quota is 16" in p["reason"]


def test_options_are_validated_and_ranked():
    c = cl.build()
    d = rc.diagnose(c, BIG)
    assert d["cause"] == "kv_oom" and d["options"][0]["patch"]["quantization"] == "fp8"
    assert all(rc.plan(c, {**BIG, **o["patch"]})["ok"] for o in d["options"])


def test_node_loss_recovers_or_degrades():
    r = scenarios.run("node_loss", 1)
    assert r["diagnosis"]["cause"] == "node_loss" and r["diagnosis"]["degraded"] and r["diagnosis"]["options"]
    assert not r["cluster"].node(r["node_loss"]["node"]).healthy
    ok = scenarios.run("node_loss", 0)
    assert not ok["diagnosis"]["degraded"]


def test_commit_is_idempotent_and_keeps_pods():
    c = cl.build()
    p = rc.plan(c, scenarios.build("healthy")["spec"])
    rc.commit(c, p)
    before = c.used("support")
    p2 = rc.plan(c, c.services["support-llama8"])
    assert p2["ok"]
    rc.commit(c, p2)
    assert c.used("support") == before


def test_healthy_does_not_alert():
    assert rc.diagnose(cl.build(), scenarios.build("healthy")["spec"])["cause"] == "healthy"


def test_intent_rules_extract_stated_numbers():
    r = intent.rules(scenarios.INTENTS[0])
    assert r == dict(model="llama-3.1-70b", tenant="search", maxModelLen=8192, expectedConcurrency=20, replicas=2)
    assert intent.rules(scenarios.INTENTS[2])["tenant"] == "research"


def test_draft_without_gateway_uses_rules(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = intent.draft(scenarios.INTENTS[0])
    assert d["source"]["used"] == "rules" and d["spec"]["replicas"] == 2 and not d["errors"]


def test_draft_rejects_model_that_contradicts_text(monkeypatch):
    from reconciler import llm
    bad = llm.Answer('{"model":"llama-3.1-8b","tenant":"search","replicas":2}', "fallback", "small model", "q", 5)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: bad)
    d = intent.draft(scenarios.INTENTS[0])
    assert d["source"]["used"] == "rules" and "disagreed" in d["source"]["rejected"] and d["spec"]["model"] == "llama-3.1-70b"


def test_draft_accepts_consistent_model_output(monkeypatch):
    from reconciler import llm
    good = llm.Answer('Sure: {"model":"llama-3.1-70b","tenant":"search","replicas":2,"maxModelLen":8192,"expectedConcurrency":20}', "free", "", "m", 5)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: good)
    d = intent.draft(scenarios.INTENTS[0])
    assert d["source"]["used"] == "model" and d["spec"]["expectedConcurrency"] == 20


def test_narration_rejects_invented_numbers(monkeypatch):
    from reconciler import llm
    r = scenarios.run("kv_oom", 0)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("This wastes 9999 GPUs.", "fallback", "small", "q", 3))
    n = narrate.narrate(r["spec"], r["diagnosis"])
    assert not n["from_model"] and "9999" in n["rejected"] and n["text"]


def test_eval_gate_passes():
    assert evaluate.run()["passed"]


def test_tidy_drops_markup_and_cut_sentence():
    assert narrate.tidy("### Note: it broke. The fix is to") == "Note: it broke."
