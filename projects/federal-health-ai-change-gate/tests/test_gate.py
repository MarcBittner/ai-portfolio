from fastapi.testclient import TestClient

from changegate.api import app
from changegate.checks import self_test, validate_change
from changegate.controls import INDEX
from changegate.samples import CHANGES

client = TestClient(app)


def run(cid):
    c = next(x for x in CHANGES if x["id"] == cid)
    return validate_change(c["title"], c["description"], c["code"], c["outputs"])


def test_lookup_endpoint_blocked_and_claims_contradicted():
    r = run("lookup-endpoint")
    assert r["verdict"] == "BLOCK" and r["exit_code"] == 1
    assert {"K02", "K03", "K04", "K07"} <= {f["check"] for f in r["findings"]}
    contradicted = {c["key"] for c in r["claims"] if c["verdict"] == "contradicted"}
    assert contradicted == {"no_phi_logged", "authz", "param_sql", "tests"}


def test_export_worker_output_and_secrets():
    r = run("ehr-export-worker")
    assert {"K01", "K05", "K06", "K08"} <= {f["check"] for f in r["findings"]}
    msgs = " ".join(f["message"] for f in r["findings"])
    assert "birthDate" in msgs and "PID-3" in msgs and "gender" in msgs


def test_clean_change_passes_and_claims_hold():
    r = run("export-refactor")
    assert r["verdict"] == "PASS" and r["exit_code"] == 0 and r["findings"] == []
    assert r["claims"] and all(c["verdict"] == "holds" for c in r["claims"])


def test_self_test_all_checks_proven_both_ways():
    st = self_test()
    assert st["ok"], [r for r in st["rows"] if not (r["fires_on_bad"] and r["silent_on_good"] and r["control_found"])]


def test_control_retrieval():
    assert INDEX.search("SQL built by joining strings with request values", 1)[0]["id"] == "SI-10"
    assert INDEX.search("credential written into source code", 1)[0]["id"] == "IA-5"


def test_api_paths():
    assert client.get("/health").status_code == 200
    assert client.post("/api/validate/lookup-endpoint").json()["verdict"] == "BLOCK"
    assert client.post("/api/validate/nope").status_code == 404
    r = client.post("/api/validate", json={"code": "x = 1", "description": "No PHI is logged."})
    assert r.json()["verdict"] == "PASS"
