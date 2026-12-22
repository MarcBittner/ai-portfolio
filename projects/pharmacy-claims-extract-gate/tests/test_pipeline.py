from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from claimgate import db, feeds, phi
from claimgate.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    db.reset()


def state():
    return client.get("/api/state").json()


def sponsor(key, s=None):
    return next(c for c in (s or state())["clients"] if c["client"] == key)


def load_mail():
    client.post("/api/feeds/mail/land")
    return client.post("/api/feeds/mail/mapping", json={"source": "amt_plan_paid", "target": "plan_paid"}).json()


def test_missing_file_holds_every_extract():
    for c in state()["clients"]:
        assert any("has not arrived" in b["reason"] for b in c["blocked_by"])
        assert client.post(f"/api/clients/{c['client']}/publish").status_code == 409


def test_renamed_column_rejects_the_file_then_replays_from_landing():
    before = sponsor("harbor")["claims"]
    rejected = client.post("/api/feeds/mail/land").json()
    mail = next(f for f in rejected["files"] if f["feed"] == "mail")
    assert mail["status"] == "rejected" and "missing plan_paid" in mail["problem"]
    assert sponsor("harbor", rejected)["claims"] == before
    assert client.post("/api/feeds/mail/land").status_code == 409
    mapping = {"source": "amt_plan_paid", "target": "plan_paid"}
    loaded = client.post("/api/feeds/mail/mapping", json=mapping).json()
    assert all(f["matches"] for f in loaded["files"])
    assert sponsor("harbor", loaded)["claims"] > before
    assert not sponsor("harbor", loaded)["blocked_by"]


def test_held_rows_need_a_sign_off():
    s = load_mail()
    assert [b["owner"] for b in sponsor("northfield", s)["blocked_by"]] == ["Client data steward"]
    assert client.post("/api/clients/northfield/signoff", json={"reason": ""}).status_code == 422
    s = client.post("/api/clients/northfield/signoff", json={"reason": "Returned to the pharmacy"}).json()
    assert not sponsor("northfield", s)["blocked_by"]


def test_extract_agrees_with_dashboard_and_lineage_and_carries_no_identifiers():
    load_mail()
    s = client.post("/api/clients/harbor/publish").json()
    extract = s["extracts"][0]
    card = sponsor("harbor", s)
    assert extract["plan_paid"] == card["plan_paid"] and extract["rows"] == card["claims"]
    parts = client.get("/api/clients/harbor/lineage").json()["parts"]
    assert round(sum(float(p["plan_paid"]) for p in parts if p["status"] == "counted"), 2) == float(card["plan_paid"])
    body = client.get(f"/api/extracts/{extract['id']}.csv").text
    assert body.splitlines()[0] == "claim_id,member_token,ndc,fill_date,generic,plan_paid"
    assert all(r["member_id"] not in body for r in feeds.rows("retail") if r["member_id"])


def test_reversals_and_duplicates_are_not_counted():
    parts = [p for c in feeds.CLIENTS for p in client.get(f"/api/clients/{c}/lineage").json()["parts"]]
    assert {p["status"] for p in parts} == {"counted", "reversed", "reversal", "duplicate"}


def test_phi_is_masked_before_it_reaches_the_warehouse():
    with db.connect() as conn:
        notes = [r["note"] for r in conn.execute("SELECT note FROM claims WHERE phi_masked > 0")]
    assert notes and all(phi.mask(n)[1] == [] for n in notes)
    assert phi.mask("ssn 912-44-0001, DOB 1/2/1960, (555) 010-1234, a@b.co")[1] == ["SSN", "DOB", "PHONE", "EMAIL"]


def test_probes_and_manifests():
    assert client.get("/health").json() == {"status": "ok"}
    assert 'claimgate_extract_blocked{client="harbor"} 1' in client.get("/metrics").text
    deploy = Path(__file__).parents[1] / "deploy"
    workload = next(yaml.safe_load_all((deploy / "k8s.yaml").read_text()))
    container = workload["spec"]["template"]["spec"]["containers"][0]
    for probe in ("readinessProbe", "livenessProbe"):
        assert client.get(container[probe]["httpGet"]["path"]).status_code == 200
    assert yaml.safe_load((deploy / "argocd-app.yaml").read_text())["kind"] == "Application"
