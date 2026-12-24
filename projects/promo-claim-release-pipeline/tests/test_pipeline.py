import pytest
from fastapi.testclient import TestClient

from promo_release import api, connectors, draft, evals
from promo_release.checks import screen_brief
from promo_release.data import ROLES, SAMPLE_BRIEFS


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "off")


@pytest.fixture
def client():
    return TestClient(api.app)


def make(client, i=0):
    s = SAMPLE_BRIEFS[i]
    r = client.post("/api/pieces", json={"brief": s["brief"], "channel": s["channel"]})
    assert r.status_code == 200, r.text
    return r.json()


def approve(client, piece):
    for role in ROLES:
        r = client.post(f"/api/pieces/{piece['id']}/sign", json={"role": role, "version": piece["version"]})
        assert r.status_code == 200, r.text
    return r.json()


def state(client):
    return client.get("/api/state").json()


def test_writer_draft_is_blocked(client):
    bad = state(client)["pieces"][0]
    codes = {f["code"] for f in bad["findings"]}
    assert {"banned_wording", "qualifier_dropped", "claim_not_current", "unsupported_claim"} <= codes
    assert client.post(f"/api/pieces/{bad['id']}/sign", json={"role": "medical", "version": 1}).status_code == 409


def test_rule_built_drafts_pass_and_say_the_model_was_not_used(client):
    for i in range(len(SAMPLE_BRIEFS)):
        piece = make(client, i)
        assert piece["findings"] == [], piece
        assert "Model not used" in piece["note"]


def test_personal_data_is_removed_and_override_flagged():
    clean, notes = screen_brief(SAMPLE_BRIEFS[2]["brief"])
    assert "example.com" not in clean and "4433" not in clean
    assert len(notes) == 3


def test_edit_clears_signoffs_and_old_version_cannot_be_signed(client):
    piece = make(client)
    client.post(f"/api/pieces/{piece['id']}/sign", json={"role": "medical", "version": 1})
    edited = client.put(f"/api/pieces/{piece['id']}", json={"subject": piece["subject"], "lines": piece["lines"][:2]}).json()
    assert edited["signoffs"] == {} and edited["version"] == 2
    assert client.post(f"/api/pieces/{piece['id']}/sign", json={"role": "legal", "version": 1}).status_code == 409


def test_release_needs_approval_and_retry_makes_no_duplicate(client):
    piece = make(client)
    assert client.post(f"/api/pieces/{piece['id']}/release", json={}).status_code == 409
    approve(client, piece)
    first = client.post(f"/api/pieces/{piece['id']}/release", json={"lose_reply": True}).json()
    assert first["status"] == "partly released"
    second = client.post(f"/api/pieces/{piece['id']}/release", json={}).json()
    assert second["status"] == "released"
    assert [d["result"] for d in second["deliveries"][-3:]] == ["already there"] * 3
    assert [len(v) for v in state(client)["records"].values()] == [1, 1, 1]


def test_withdrawn_claim_recalls_released_piece_once(client):
    piece = make(client)
    approve(client, piece)
    client.post(f"/api/pieces/{piece['id']}/release", json={})
    claim = piece["lines"][1]["claim_id"]
    bad = client.post("/api/simulate/withdraw", json={"claim_id": claim, "bad_signature": True})
    assert bad.status_code == 401 and state(client)["pieces"][0]["status"] == "released"
    done = client.post("/api/simulate/withdraw", json={"claim_id": claim, "event_id": "evt-1"}).json()
    assert done["recalled"] == [piece["id"]]
    assert client.post("/api/simulate/withdraw", json={"claim_id": claim, "event_id": "evt-1"}).json()["duplicate"]
    s = state(client)
    assert {r["state"] for rs in s["records"].values() for r in rs} == {"recalled"}
    assert s["log_intact"]


def test_webhook_route_rejects_unsigned_and_accepts_signed(client):
    state(client)
    raw = connectors.event_body("evt-2", "C-03")
    assert client.post("/hooks/vault", content=raw).status_code == 401
    assert client.post("/hooks/vault", content=raw, headers={"x-signature": connectors.sign(api.SECRET, raw)}).status_code == 200


def test_visitors_are_separate(client):
    make(client)
    assert len(state(TestClient(api.app))["pieces"]) == 1


def test_model_picks_claims_but_cannot_word_them(client, monkeypatch):
    answer = '{"subject": "Veltrazine cures psoriasis", "opening": "Time for a fresh look?", "claim_ids": ["C-03", "C-99", "C-08"]}'
    monkeypatch.setattr(draft.llm, "chat", lambda *a, **k: (answer, "test model"))
    piece = make(client)
    assert piece["author"] == "model (test model)" and piece["findings"] == []
    assert [x["claim_id"] for x in piece["lines"]] == [None, "C-03"]
    assert piece["subject"] == "For your practice" and "subject failed the checks" in piece["note"]


def test_unreadable_model_answer_falls_back(client, monkeypatch):
    monkeypatch.setattr(draft.llm, "chat", lambda *a, **k: ("sorry", "test model"))
    piece = make(client)
    assert piece["author"] == "rule-built writer" and "not a usable plan" in piece["note"]


def test_eval_set_reports_its_misses():
    result = evals.run()
    missed = [r["text"] for r in result["rows"] if r["result"] == "missed"]
    assert missed == ["Feel like yourself again.", "Thousands of people have already made the switch."]
    assert not [r for r in result["rows"] if r["result"] == "wrongly blocked"]
