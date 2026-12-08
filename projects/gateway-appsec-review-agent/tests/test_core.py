import ast
import re
from pathlib import Path

import pytest

from gateway_appsec import agent as agent_mod
from gateway_appsec import analysis, authzgen, llm
from gateway_appsec.agent import Run, forge_jwt
from gateway_appsec.evaluate import GATE, evaluate
from gateway_appsec.guard import Blocked, Guard, Killed, Scope
from gateway_appsec.sample_gw import HOST, SampleGateway
from gateway_appsec.truth import DECOYS, GROUND_TRUTH

SRC = Path(agent_mod.__file__).parent


@pytest.fixture(scope="module")
def ev():
    return evaluate()


@pytest.fixture(scope="module")
def run():
    r = Run(delay=0)
    r.execute()
    return r


def test_gate_passes_with_verifier(ev):
    v = ev["verify"]
    assert v["gate_pass"]
    assert v["precision"] >= GATE["precision"] and v["recall"] >= GATE["recall"] and v["decoys_reported"] == 0
    assert v["true_positives"] == len(GROUND_TRUTH) == 12


def test_naive_mode_reports_every_decoy(ev):
    n = ev["naive"]
    assert n["decoys_reported"] == len(DECOYS) == 3
    assert not n["gate_pass"] and n["precision"] < GATE["precision"]


def test_static_and_dynamic_each_miss_something(ev):
    assert ev["static_only"]["recall"] < 0.9 and ev["dynamic_only"]["recall"] < 0.9
    assert ev["static_only"]["precision"] == 1.0 == ev["dynamic_only"]["precision"]


def test_agent_modules_never_import_ground_truth():
    for p in SRC.glob("*.py"):
        if p.name in ("truth.py", "evaluate.py", "api.py"):
            continue
        assert "gateway_appsec.truth" not in p.read_text(encoding="utf-8"), p.name


def test_decoys_rejected_with_reason(run):
    rej = {f["kind"]: f for f in run.board.findings("rejected")}
    assert set(rej) == {"cmd-inj", "sql-dyn", "anon-route"}
    assert "constant" in rej["cmd-inj"]["verification"]["reason"]
    assert "constant" in rej["sql-dyn"]["verification"]["reason"]
    assert "no tenant data" in rej["anon-route"]["verification"]["reason"]


def test_every_reported_finding_has_reproducible_evidence(run):
    gw = SampleGateway()
    for f in run.reported():
        assert f["evidence"] and f["evidence"][0]["snippet"] and f["verification"]["reason"]
        r = f["repro"]
        if r:
            resp = gw.handle(HOST, r["method"], r["path"], r.get("headers"), r.get("query"), r.get("body"))
            assert resp.status < 500, f["id"]
        else:
            file, line = f["evidence"][0]["where"].rsplit(":", 1)
            assert int(line) >= 1 and file


def test_static_evidence_points_at_real_lines(run):
    for f in run.reported():
        for ev in f["evidence"]:
            m = re.match(r"(.+):(\d+)$", ev["where"])
            if m and m.group(1) in run._src:
                assert ev["snippet"] in run._src[m.group(1)].splitlines()[int(m.group(2)) - 1]


def test_corroboration_merges_static_and_dynamic(run):
    by = {f["loc"]: f for f in run.reported()}
    assert set(by["auth.py"]["found_by"]) <= {"sast", "authn"}
    sqli = next(f for f in run.reported() if f["loc"] == "GET /model/info")
    assert set(sqli["found_by"]) == {"sast", "fuzz"} and sqli["kind"] == "sqli"
    assert len({(f["cls"], f["loc"]) for f in run.reported()}) == len(run.reported())


def test_severity_and_ranking_come_from_vector(run):
    ranked = run.ranked()
    assert [f["cvss"] for f in ranked] == sorted((f["cvss"] for f in ranked), reverse=True)
    assert ranked[0]["severity"] == "critical"


def test_out_of_scope_leads_refused(run):
    blocked = [e for e in run.events if e["type"] == "blocked"]
    reasons = " ".join(e["reason"] for e in blocked)
    assert run.blocked == 3 and "billing.sample.internal" in reasons and "/internal" in reasons and "sample repository" in reasons


def test_guard_rules():
    g = Guard(Scope(max_requests=2))
    g.check(HOST, "/v1/models", "GET")
    with pytest.raises(Blocked):
        g.check("evil.example", "/", "GET")
    with pytest.raises(Blocked):
        g.check(HOST, "/internal/metrics", "GET")
    with pytest.raises(Blocked):
        g.check(HOST, "/internal", "GET")
    with pytest.raises(Blocked):
        g.check(HOST, "/x", "DELETE")
    g.check(HOST, "/y", "GET")
    with pytest.raises(Blocked, match="budget"):
        g.check(HOST, "/z", "GET")


@pytest.mark.parametrize("path", ["../../etc/passwd", "/etc/passwd", "a/../../x", "..", "auth.py\x00.txt"])
def test_guard_blocks_file_escapes(path):
    with pytest.raises(Blocked):
        Guard().check_file(path)


def test_guard_allows_sample_files():
    assert Guard().check_file("routes.py") == "routes.py"
    assert Guard().check_file("./files/Dockerfile") == "files/Dockerfile"


def test_kill_switch_before_start():
    r = Run(delay=0)
    r.kill()
    r.execute()
    assert r.status == "killed" and r.guard.used == 0
    assert r.events[-1]["type"] == "killed"


def test_kill_switch_mid_run():
    r = Run(delay=0)
    n = {"c": 0}
    orig = r.call

    def counting(*a, **k):
        n["c"] += 1
        if n["c"] == 8:
            r.kill()
        return orig(*a, **k)
    r.call = counting
    r.execute()
    assert r.status == "killed" and 0 < r.guard.used < 69
    assert not r.board.findings("verified")[len(r.board.findings("verified")):]


def test_budget_exhaustion_stops_calls_not_the_run():
    r = Run(delay=0, scope=Scope(max_requests=5))
    r.execute()
    assert r.guard.used == 5 and r.blocked > 3


def test_authz_generated_tests_are_valid_python_and_match_run(run):
    ast.parse(run.authz_tests)
    cs = authzgen.cases(run.routes())
    assert run.authz_stats == {"cases": len(cs), "violations": 3}
    assert "def test_access" in run.authz_tests and "'POST', '/key/generate'" in run.authz_tests
    deny = [c for c in cs if c["id"] == "team-a POST /key/generate"][0]
    assert deny["expect_allow"] is False


def test_analysis_sql_taint():
    src = ("class S:\n"
           "    def a(self, x):\n        q = 'S ' + x\n        return self.db.execute(q)\n"
           "    def b(self, x):\n        return self.db.execute(f'S {T} ?', (x,))\n")
    assert analysis.sql_is_tainted(src, 4) is True
    assert analysis.sql_is_tainted(src, 6) is False


def test_analysis_subprocess_constness():
    src = ("import subprocess\n"
           "subprocess.run(['git', 'x'])\n"
           "subprocess.run(cmd)\n"
           "subprocess.run(['a'], shell=True)\n")
    assert [analysis.subprocess_is_dynamic(src, n) for n in (2, 3, 4)] == [False, True, True]


def test_route_table_and_locate():
    src = (SRC / "sample_gw" / "routes.py").read_text(encoding="utf-8")
    t = analysis.route_table(src)
    assert t["key_generate"]["route"] == "POST /key/generate" and t["health"]["public"] and t["cache_import"]["admin"]
    store = (SRC / "sample_gw" / "store.py").read_text(encoding="utf-8")
    hits = {h["kind"]: h for h in analysis.python_detectors("store.py", store)}
    assert analysis.locate(t, store, hits["pickle"]) == "POST /cache/import"
    assert analysis.locate(t, store, hits["cmd-inj"]) == "store.py"


def test_jwt_none_and_signature_handling():
    gw = SampleGateway()
    ok = gw.handle(HOST, "GET", "/spend/logs", {"authorization": "Bearer " + forge_jwt("none", {"team": "team-a"})})
    bad = gw.handle(HOST, "GET", "/spend/logs", {"authorization": "Bearer " + forge_jwt("HS256", {"team": "team-a"}, "AAAA")})
    assert ok.status == 200 and bad.status == 401


def test_summary_rejects_invented_numbers(monkeypatch, run):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "We found 99 critical issues.", "tier": "fallback", "label": "x"})
    out = run.executive_summary()
    assert out["tier"] == "offline" and "99" not in out["text"] and "12 issues" in out["text"]


def test_summary_accepts_model_text_with_known_numbers(monkeypatch, run):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "12 issues were confirmed.", "tier": "fallback", "label": "small model"})
    assert run.executive_summary()["tier"] == "fallback"


def test_report_lists_pocs_and_ranks(run):
    md = run.report_markdown()
    assert md.index("CRITICAL") < md.index("MEDIUM") and "$BASE/target/key/generate" in md
    assert md.count("\n## ") == 12


def test_store_key_mint_is_bounded():
    from gateway_appsec.sample_gw.store import Store
    s = Store()
    for _ in range(200):
        s.mint_key("t", "user")
    with pytest.raises(ValueError):
        s.mint_key("t", "user")


def test_killed_is_blocked_subclass():
    assert issubclass(Killed, Blocked)
