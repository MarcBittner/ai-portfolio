from landing_gate import build, changes, dora, graph, pipeline, review, sbom
from landing_gate.evaluate import run as run_eval
from landing_gate.repo import BASE


def run(cid):
    c = changes.get(cid)
    return pipeline.run(c, changes.tree_of(c), record=False)


def test_import_graph_reaches_targets():
    g = graph.Graph(BASE)
    assert g.targets == ["cmd/api", "cmd/billing", "cmd/worker"]
    assert "internal/ledger" in g.closure("cmd/billing")
    assert "internal/ledger" not in g.closure("cmd/api")
    assert "golang.org/x/crypto" in g.modules_of("cmd/api")


def test_base_builds_are_reproducible():
    assert all(b["reproducible"] for b in build.build_all(BASE).values())


def test_comment_only_change_leaves_artifacts_unchanged():
    t = changes.apply([("internal/ledger/ledger.go", "// Total returns", "// note\n// Total returns")])
    assert build.digest(t, "cmd/billing", build.ENV_A) == build.digest(BASE, "cmd/billing", build.ENV_A)


def test_clock_in_package_var_breaks_reproducibility():
    r = run("C-06")
    b = r["builds"]["cmd/api"]
    assert not b["reproducible"] and b["a"] != b["b"]
    assert b["sources"][0]["file"] == "internal/httpx/httpx.go"
    assert r["decision"]["lane"] == "BLOCK" and r["decision"]["gates"][0]["id"] == "G1"


def test_docs_change_lands_directly_with_no_artifact():
    r = run("C-01")
    assert r["decision"]["lane"] == "LAND_DIRECT" and r["changed_artifacts"] == []


def test_vulnerable_bump_is_fixed_not_blocked():
    r = run("C-05")
    s = r["sbom"]["cmd/api"]
    assert s["vulns_before"] and not s["vulns_after"]
    assert r["decision"]["lane"] == "AUTO_MERGE"


def test_licence_secret_tests_and_auth_lanes():
    assert run("C-07")["decision"]["gates"][0]["id"] == "G3"
    assert run("C-11")["decision"]["gates"][0]["id"] == "G4"
    assert run("C-09")["decision"]["gates"][0]["id"] == "G5"
    r = run("C-08")
    assert r["decision"]["lane"] == "HUMAN_REVIEW" and r["decision"]["review_owners"] == ["security"]


def test_attestation_verifies_and_detects_tamper():
    r = run("C-04")
    a = r["attestations"]["cmd/api"]
    assert a["verify"]["ok"]
    comps = [dict(c) for c in r["sbom"]["cmd/api"]["components"]]
    comps[0]["version"] = "9.9.9"
    assert not sbom.verify(a["attestation"], comps)["sbom_matches"]
    forged = {**a["attestation"], "decision": "LAND_DIRECT", "subject": "sha256:00"}
    assert not sbom.verify(forged, r["sbom"]["cmd/api"]["components"])["signature_valid"]


def test_blocked_change_gets_no_attestation():
    assert run("C-06")["attestations"] == {}


def test_review_validator_rejects_invented_numbers_and_merge_calls():
    f = {"files": ["internal/ledger/ledger.go"], "gates": [], "artifacts": ["cmd/billing"], "score": 8}
    assert review.validate("Renames a variable in internal/ledger/ledger.go; risk is low.", f) is None
    assert "numbers" in review.validate("Touches internal/ledger/ledger.go and 4711 lines.", f)
    assert "merge call" in review.validate("Touches internal/ledger/ledger.go, safe to merge now.", f)
    assert "files" in review.validate("A change that does a thing with moderate risk overall here.", f)


def test_eval_gate_and_per_class():
    ev = run_eval()
    assert ev["unsafe_landed"] == 0 and ev["gate_passes"]
    assert ev["misses"] == [], ev["misses"]
    assert ev["naive"]["unsafe_landed"] > 0
    assert set(ev["per_class"]) == {"LAND_DIRECT", "AUTO_MERGE", "HUMAN_REVIEW", "BLOCK"}


def test_dora_gate_beats_pr_only_and_is_deterministic():
    a, b = dora.simulate(), dora.simulate()
    assert a == b
    assert a["with_gate"]["lead_p50_h"] < a["pr_only"]["lead_p50_h"]
    assert a["with_gate"]["failures"] == 0 < a["pr_only"]["failures"]
    assert dora.simulate(reviewer_miss=0.0)["pr_only"]["failures"] == 0
