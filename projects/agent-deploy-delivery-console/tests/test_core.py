import pytest

from delivery_console import checks, deploy, evaluate, facts, gen, pipeline
from delivery_console.data import CUSTOMERS


def test_facts_come_from_notes_and_repo_with_sources():
    f = facts.extract(CUSTOMERS["quill"], CUSTOMERS["quill"]["repo"])
    assert (f["region"], f["min_tasks"], f["cost_center"], f["port"], f["health_path"]) == ("eu-west-1", 2, "CC-9027", 3000, "/health")
    assert f["notes"]["region"]["source"] == "q1" and f["repo"]["private_registry"]["host"] == "npm.quill.example"
    assert [e["name"] for e in f["repo"]["secret_envs"]] == ["RECORDS_API_KEY"]


def test_clean_customer_is_ready_only_after_validators_and_waits_for_approval():
    r = pipeline.run("marlow")
    assert r["verify"]["ready"] and r["status"] == "needs approval" and r["smoke"] is None
    assert r["deploy"]["plan"]["add"] and not r["verify"]["failing"]


def test_approval_is_enforced_by_hash_and_name():
    h = pipeline.run("marlow")["deploy"]["plan"]["hash"]
    assert pipeline.run("marlow", approved_by="", approved_hash=h)["deploy"]["status"] == "awaiting_approval"
    assert pipeline.run("marlow", approved_by="lead", approved_hash="nope")["deploy"]["status"] == "refused"
    live = pipeline.run("marlow", approved_by="lead", approved_hash=h)
    assert live["status"] == "live and verified" and live["smoke"]["ok"]


def test_agent_gets_stuck_and_only_a_good_hint_unblocks():
    r = pipeline.run("quill")
    assert r["implement"]["stuck"]["tried"] == ["plain", "arg_token"] and r["status"] == "agent stuck"
    assert r["implement"]["attempts"][0]["build_log"][-1].startswith("ERROR")
    for bad in ("try harder", "bake the token with ARG"):
        assert pipeline.run("quill", hints=[bad])["implement"]["stuck"]
    ok = pipeline.run("quill", hints=["use a BuildKit secret mount"])
    assert not ok["implement"]["stuck"] and ok["verify"]["ready"] and "npm_token" in ok["implement"]["artefacts"]["Dockerfile"]


def test_stuck_agent_cannot_be_applied_even_when_approved():
    r = pipeline.run("quill", approved_by="lead", approved_hash="x")
    assert r["deploy"]["status"] == "refused" and r["smoke"] is None


def test_broken_customer_is_diagnosed_and_fix_needs_new_approval():
    h = pipeline.run("tidewater")["deploy"]["plan"]["hash"]
    bad = pipeline.run("tidewater", approved_by="lead", approved_hash=h)
    d = bad["smoke"]["diagnosis"]
    assert bad["status"] == "live, smoke failed" and d["cause"] == "health_path_mismatch" and d["note"]["id"] == "t2"
    assert d["patch"] == "health_alias:/health"
    again = pipeline.run("tidewater", patches=[d["patch"]], approved_by="lead", approved_hash=h)
    assert again["deploy"]["status"] == "refused"
    h2 = pipeline.run("tidewater", patches=[d["patch"]])["deploy"]["plan"]["hash"]
    fixed = pipeline.run("tidewater", patches=[d["patch"]], approved_by="lead", approved_hash=h2)
    assert fixed["status"] == "live and verified"


def test_risk_about_the_customer_load_balancer_is_derived_from_the_note():
    risks = pipeline.run("tidewater")["plan"]["risks"]
    r = next(x for x in risks if "probes /health" in x["text"])
    assert r["sources"][0] == "t2" and any(s.startswith("app/main.py:") for s in r["sources"])


@pytest.mark.parametrize("cid,art,old,new,want", [(m[0], m[1], m[2], m[3], m[4]) for m in evaluate.MUTATIONS if not m[2].startswith("re:")])
def test_each_mutation_is_blocked(cid, art, old, new, want):
    r = pipeline.run(cid, hints=["secret mount"] if cid == "quill" else [])
    a = dict(r["implement"]["artefacts"])
    a[art] = a[art].replace(old, new, 1)
    f = facts.extract(CUSTOMERS[cid], CUSTOMERS[cid]["repo"])
    res = checks.run(a, f, CUSTOMERS[cid]["repo"])
    assert want in res["failing"] and not res["ready"]


def test_diagnosis_signatures():
    assert deploy.diagnose("GET /x -> 404")["cause"] == "health_path_mismatch"
    assert deploy.diagnose("exit code 137")["cause"] == "oom"
    assert deploy.diagnose("???")["cause"] == "inconclusive"


def test_patch_input_is_validated():
    repo = CUSTOMERS["marlow"]["repo"]
    assert deploy.apply_patches(repo, ["health_alias:/../etc"]) == repo
    assert '"/live"' in deploy.apply_patches(repo, ["health_alias:/live"])["app/main.py"]


def test_hint_mapping():
    assert gen.hint_strategy("use buildkit") == "secret_mount"
    assert gen.hint_strategy("hello") is None


def test_eval_gate_passes_offline():
    r = evaluate.run()
    assert r["gate_pass"] and r["mutations"]["false_ready"] == 0
