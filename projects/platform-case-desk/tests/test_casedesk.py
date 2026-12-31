from fastapi.testclient import TestClient

from casedesk.api import app
from casedesk.samples import SAMPLES

client = TestClient(app)
TEXT = {s["id"]: s["text"] for s in SAMPLES}


def analyse(text):
    return client.post("/api/analyse", json={"text": text}).json()


def without(text, command):
    blocks = text.split("$ ")
    return "$ ".join(b for b in blocks if not b.startswith(command))


def test_slow_api_is_traced_to_the_storage_paths():
    r = analyse(TEXT["san"])
    top = r["cases"][0]
    assert top["id"] == "san-paths" and "SCSI host 2" in top["cause"]
    assert {"etcd", "kube-apiserver"} <= {e["text"].split()[0] for e in top["symptoms"]}
    lines = TEXT["san"].splitlines()
    assert all(e["text"] == " ".join(lines[e["line"] - 1].split()) for e in top["evidence"])
    assert [c["id"] for c in r["cases"]] == ["san-paths"]
    assert r["gate"]["verdict"] == "NO-GO" and "sdd" in r["ticket"]["vendor"]


def test_each_sample_gets_its_own_answer():
    ids = {k: [c["id"] for c in analyse(v)["cases"]] for k, v in TEXT.items()}
    assert ids["drain"] == ["pdb-case-index-search", "vm-pinned", "gitops"]
    assert ids["memory"] == ["memory", "acm"]
    assert ids["nic"] == ["nic-errors"]
    assert ids["healthy"] == []


def test_gate_never_says_go_on_missing_output():
    assert analyse(TEXT["healthy"])["gate"]["verdict"] == "GO"
    r = analyse(without(TEXT["healthy"], "oc get mcp"))
    assert r["gate"] == {"verdict": "NOT DECIDED", "blockers": [], "missing": ["$ oc get mcp"]}


def test_degraded_operator_without_evidence_gets_no_invented_cause():
    r = analyse(without(TEXT["san"], "multipath"))
    assert [c["id"] for c in r["cases"]] == ["unexplained"]
    assert r["gate"]["verdict"] == "NO-GO"


def test_wrong_input_names_the_field():
    for body, field in (({"text": "hello"}, "text"), ({"text": "$ oc get co\nfoo bar"}, "text"),
                        ({"text": "x" * 60_001}, "text"), ({}, "text")):
        r = client.post("/api/analyse", json=body)
        assert r.status_code == 422 and r.json()["field"] == field, body


def test_a_broken_pool_with_no_shown_cause_blocks_the_gate():
    lines = TEXT["healthy"].splitlines()
    at = next(i for i, line in enumerate(lines) if line.startswith("worker ") and "True" in line)
    lines[at] = lines[at].replace("False   ", "True    ")
    r = analyse("\n".join(lines))
    assert [c["id"] for c in r["cases"]] == ["unexplained"] and r["gate"]["verdict"] == "NO-GO"
