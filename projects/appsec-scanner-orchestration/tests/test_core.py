from appsec_orch.chains import build
from appsec_orch.core import dedupe, evaluate_findings, naive_baseline, normalize, run_pipeline
from appsec_orch.evaluate import evaluate
from appsec_orch.kyverno import for_findings


def test_normalize_and_dedupe_merges_ssrf_rules():
    raw = normalize()
    assert len(raw) == 18
    merged = dedupe(raw)
    assert len(merged) == 17
    ssrf = next(f for f in merged if f["category"] == "ssrf")
    assert len(ssrf["tools"]) == 2 and ssrf["severity"] == "high"


def test_triage_suppresses_decoys_and_keeps_real():
    by = {(f["path"], f["category"]): f for f in run_pipeline()["findings"]}
    assert by[("web/src/Receipt.tsx", "xss")]["status"] == "suppressed"
    assert by[("tests/test_webhooks.py", "assert")]["status"] == "suppressed"
    assert by[(".env.example", "secret")]["status"] == "suppressed"
    assert by[("requirements.txt", "ADV-2026-0103")]["status"] == "suppressed"
    assert by[("Dockerfile (base image)", "ADV-2026-0105")]["status"] == "tracked"
    assert by[("src/payments/webhooks.py", "ssrf")]["status"] == "open"


def test_ranking_puts_unauthenticated_ssrf_first():
    assert run_pipeline()["findings"][0]["category"] == "ssrf"


def test_evaluation_beats_naive_with_no_missed_real_finding():
    p = run_pipeline()
    o, n = evaluate_findings(p["findings"]), naive_baseline(p["raw"])
    assert o["missed"] == 0 and o["false_alarms"] == 0 and n["false_alarms"] == 5
    assert evaluate()["pass"] is True


def test_chains_need_every_link_open():
    f = run_pipeline()["findings"]
    assert {c["id"] for c in build(f)} == {"C1", "C2"}
    for x in f:
        if x["category"] == "imds-v2":
            x["status"] = "suppressed"
    assert {c["id"] for c in build(f)} == {"C2"}


def test_kyverno_only_for_open_k8s_findings():
    names = {p["name"] for p in for_findings(run_pipeline()["findings"])}
    assert names == {"disallow-privilege-escalation", "require-pinned-image-tag", "default-deny-networkpolicy"}
