import pytest
from fastapi.testclient import TestClient

from botdetect import detect, enforce, evaluate, gen, narrate, service
from botdetect.api import app
from botdetect.gen import ABUSIVE


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    service.LABELS.clear()
    service.PROPOSALS.clear()
    service.AUDIT.clear()


def test_generator_is_deterministic_and_sized():
    a, b = gen.generate(1), gen.generate(1)
    assert a["events"] == b["events"]
    assert len(a["accounts"]) == 523
    truth = {t: sum(1 for x in a["accounts"] if x["truth"] == t) for t in ("human", "ci", "crawler", "fake_wave", "download_ring", "scraper")}
    assert truth == {"human": 400, "ci": 12, "crawler": 3, "fake_wave": 60, "download_ring": 40, "scraper": 8}


def test_detection_reads_no_ground_truth():
    import inspect

    assert "truth" not in inspect.getsource(detect).replace('r["truth"] in ABUSIVE', "").replace("ys = [1.0 if r[\"truth\"] in ABUSIVE", "")


def test_campaign_1_finds_every_abusive_account_and_no_legitimate_one():
    e = evaluate.campaign_eval(1)
    by = {r["class"]: r for r in e["classes"]}
    assert all(by[k]["flagged"] == by[k]["n"] for k in ABUSIVE)
    assert e["false_flags"] == 0 and e["gate"]["pass"]


def test_legitimate_automation_is_exempt_even_though_it_looks_anomalous():
    c = service.campaign(1)
    res = c.run()
    ci = [a for a, r in c.traffic.rows.items() if r["truth"] == "ci"]
    crawlers = [a for a, r in c.traffic.rows.items() if r["truth"] == "crawler"]
    assert all(a in res.exempt for a in ci + crawlers)
    assert sum(res.scores[a] >= detect.ANOMALY_THRESHOLD for a in ci + crawlers) >= 10
    assert all(res.verdict[a] == "exempt_automation" for a in ci + crawlers)


def test_spoofed_crawler_claim_is_not_exempt():
    c = service.campaign(1)
    res = c.run()
    assert len(res.spoofed) == 4
    assert all(a not in res.exempt and res.verdict[a] == "scraper_suspect" for a in res.spoofed)


def test_campaign_2_blocklists_collapse_but_graph_and_model_hold():
    s = {r["signal"]: r for r in evaluate.signals()["signals"]}
    assert s["user_agent_blocklist"]["tpr_c1"] > 0.9 and s["user_agent_blocklist"]["tpr_c2"] == 0
    assert s["subnet_blocklist"]["tpr_c2"] == 0 and s["shared_device"]["tpr_c2"] == 0
    assert s["co_target_graph"]["tpr_c2"] > 0.4
    assert s["supervised_model"]["tpr_c2"] > 0.9


def test_campaign_2_gate_and_honest_false_flags():
    e = evaluate.campaign_eval(2)
    assert e["gate"]["pass"]
    assert 0 < e["false_flags"] <= 8


def test_classifier_generalises_to_held_out_accounts():
    k = evaluate.classifier_eval()
    assert k["held_out_campaign_1"]["precision"] >= 0.95 and k["held_out_campaign_1"]["recall"] >= 0.95


def test_validate_rejects_invented_ids_and_numbers():
    cs = {"members": ["uabc", "udef"]}
    out = narrate.validate("Seen on [acct:uabc] and [acct:uzzz]; 77 accounts, 60 shared.", cs, "accounts: 60")
    assert out["cited_ok"] == ["uabc"] and out["cited_rejected"] == ["uzzz"]
    assert out["numbers_not_in_facts"] == ["77"]
    assert "[unverified id]" in out["text"]


def test_note_without_gateway_is_labelled_template():
    n = narrate.note(1, "C1", "t")
    assert n["tier"] == "template" and n["model_note"] is None and "fake-account wave" in n["template"]


def test_proposal_guard_and_shadow_collateral():
    p, _ = enforce.propose(2, "C1")
    assert p["hard"]["accounts"] + p["soft"]["accounts"] == p["guard"]["blast_radius"]
    assert p["soft"]["accounts"] > 0
    assert p["shadow"]["legit_hit_hard"] <= p["shadow"]["legit_hit_soft"] + 1
    done, _ = enforce.decide(p["id"], True)
    assert done["status"] == "applied (simulated)"
    again, err = enforce.decide(p["id"], True)
    assert again is None and "already" in err


def test_rejected_case_gets_no_proposal_and_leaves_flag_count():
    c = TestClient(app)
    before = c.get("/api/run?campaign=1").json()["funnel"]["flagged"]
    after = c.post("/api/label", json={"campaign": 1, "case": "C2", "verdict": "rejected"}).json()["funnel"]["flagged"]
    assert after == before - 40
    assert c.post("/api/propose", json={"campaign": 1, "case": "C2"}).status_code == 409
    mon = c.get("/api/monitor").json()
    assert mon["rejected"] == 1 and mon["analyst_false_positive_rate"] == 1.0


def test_api_paths():
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    assert c.get("/api/run?campaign=3").status_code == 422
    d = c.get("/api/case?campaign=1&id=C1").json()
    assert d["kind"] == "fake_account_wave" and d["members"] == 60 and d["graph"]["edges"]
    assert c.get("/api/case?campaign=1&id=ZZ").status_code == 404
    assert "OVER (PARTITION BY" in c.get("/api/sql").json()["gaps"]
    assert c.get("/").status_code == 200
