from mfad import cicd

ALL_ON = {k["id"]: True for k in cicd.KNOBS}


def test_baseline_is_noisy_and_report_only():
    r = cicd.scan({})
    assert r["overall"] == {"tp": 7, "fp": 5, "fn": 10, "precision": 0.583, "recall": 0.412}
    sast = r["tools"]["sast"]
    assert (sast["tp"], sast["fp"], sast["fn"], sast["precision"], sast["recall"]) == (6, 3, 2, 0.667, 0.75)
    assert sast["reported"] == 9 and sast["items"] == 11
    assert r["tools"]["secrets"]["tp"] == 0 and r["tools"]["secrets"]["fp"] == 1
    assert r["tools"]["dast"]["tp"] == 0 and r["tools"]["dast"]["fn"] == 5
    assert r["gate"]["verdict"] == "PASS" and r["gate"]["mode"] == "report-only"


def test_tuned_pipeline_is_perfect_and_blocks():
    r = cicd.scan(ALL_ON)
    assert r["overall"] == {"tp": 17, "fp": 0, "fn": 0, "precision": 1.0, "recall": 1.0}
    for tool in ("sast", "secrets", "sca", "dast"):
        assert r["tools"][tool]["precision"] == 1.0 and r["tools"][tool]["recall"] == 1.0
    assert r["gate"]["verdict"] == "BLOCK" and r["gate"]["mode"] == "blocking"
    assert len(r["gate"]["blocking"]) >= 10
    assert len(r["false_positives_cleared"]) == 5
    assert all(f["reason"] for f in r["false_positives_cleared"])


def test_gate_block_knob_only_changes_the_gate():
    r = cicd.scan({"gate_block": True})
    assert r["overall"] == cicd.scan({})["overall"]
    assert r["gate"]["verdict"] == "BLOCK" and r["gate"]["mode"] == "blocking"


def _tool(r, tid):
    return {k: r["tools"][tid][k] for k in ("tp", "fp", "fn")}


def test_each_tuning_knob_changes_only_its_target():
    base = cicd.scan({})
    expectations = {
        "sast_authz_query": ("sast", {"tp": 8, "fp": 3, "fn": 0}),
        "sast_sanitizers": ("sast", {"tp": 6, "fp": 2, "fn": 2}),
        "sast_path_filters": ("sast", {"tp": 6, "fp": 2, "fn": 2}),
        "sast_route_scope": ("sast", {"tp": 6, "fp": 2, "fn": 2}),
        "secrets_fleet_pattern": ("secrets", {"tp": 2, "fp": 1, "fn": 0}),
        "secrets_docs_exclude": ("secrets", {"tp": 0, "fp": 0, "fn": 2}),
        "sca_index_policy": ("sca", {"tp": 2, "fp": 1, "fn": 0}),
        "sca_dev_scope": ("sca", {"tp": 1, "fp": 0, "fn": 1}),
        "dast_auth_scan": ("dast", {"tp": 5, "fp": 0, "fn": 0}),
    }
    for knob, (tool, expected) in expectations.items():
        r = cicd.scan({knob: True})
        assert _tool(r, tool) == expected, knob
        for other in ("sast", "secrets", "sca", "dast"):
            if other != tool:
                assert _tool(r, other) == _tool(base, other), (knob, other)


def test_scan_rejects_unknown_knob_in_api():
    from fastapi.testclient import TestClient

    from mfad import api
    c = TestClient(api.app)
    assert c.post("/api/cicd/scan", json={"tuning": {"nope": True}}).status_code == 400


def test_workflow_baseline_is_blocked_with_expected_rules():
    r = cicd.review_workflow(cicd.WORKFLOW_BASELINE)
    assert r["verdict"] == "BLOCK"
    rules = {f["rule"] for f in r["findings"]}
    assert {"pull_request_target", "unpinned_action", "write_all", "script_injection", "missing_scan"} == rules
    assert r["counts"]["Critical"] == 1 and r["counts"]["High"] == 1
    assert r["counts"]["Medium"] == 2 + 1 + 4  # 2 unpinned actions, write-all, 4 missing scans
    trig = next(f for f in r["findings"] if f["rule"] == "pull_request_target")
    assert trig["line"] == cicd.samples.line_in(cicd.WORKFLOW_BASELINE, "pull_request_target")
    assert "line " in trig["title"]


def test_workflow_hardened_passes():
    r = cicd.review_workflow(cicd.WORKFLOW_HARDENED)
    assert r["verdict"] == "PASS" and r["findings"] == []
    assert "all four scans present" in r["explanation"]


def test_workflow_paste_catches_injection_and_unpinned_only():
    text = '''name: x
on: pull_request
permissions:
  contents: read
jobs:
  scan:
    steps:
      - uses: actions/checkout@main
      - run: echo "${{ github.head_ref }}"
      - uses: github/codeql-action/init@11bd71901bbe5b1630ceea73d27597364c9af683
      - uses: gitleaks/gitleaks-action@ff98106e4c7b2bc287b24eaf42907196329070c7
      - uses: actions/dependency-review-action@da24556b548a50705dd671f47852072ea4c105d9
      - run: python -m dast --auth-env DAST_TOKEN
'''
    r = cicd.review_workflow(text)
    rules = sorted(f["rule"] for f in r["findings"])
    assert rules == ["script_injection", "unpinned_action"]
    assert r["verdict"] == "BLOCK"
    med_only = "name: x\non: pull_request\njobs:\n  s:\n    steps:\n      - uses: a/b@v1\n"
    assert cicd.review_workflow(med_only)["verdict"] == "WARN"
    clean = text.replace("actions/checkout@main", "actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683").replace(
        '- run: echo "${{ github.head_ref }}"', "- run: echo ok")
    assert cicd.review_workflow(clean)["verdict"] == "PASS"
