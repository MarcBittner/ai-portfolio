from fastapi.testclient import TestClient

from agent_gate import phases, review
from agent_gate.api import app
from agent_gate.cases import BY_ID, PR, File
from agent_gate.evaluate import run
from agent_gate.gate import decide

client = TestClient(app)


def one(path: str, diff: str) -> PR:
    return PR("X", "x", "x", (File(path, diff),), "")


def test_labelled_cases():
    r = run()
    assert r["passes"], [x for x in r["rows"] if x["expected"] != x["got"]]


def test_each_blocker_names_its_rule():
    want = {"PR-201": "AUTHZ-OBJECT", "PR-202": "AUTHZ-REMOVED", "PR-203": "SECRET", "PR-204": "PHI-EGRESS", "PR-205": "IAM-WILDCARD", "PR-206": "GATE-TAMPER"}
    for pid, rule in want.items():
        assert rule in {f["rule"] for f in decide(BY_ID[pid])["findings"]}


def test_secret_value_is_not_echoed():
    assert "9fQ2mX7p" not in str(decide(BY_ID["PR-203"])["findings"])


def test_redacted_prompt_and_scoped_iam_pass():
    assert decide(one("api/services/s.py", "+summary = external_llm.complete(redact(note.text))"))["lane"] == "MERGE"
    assert decide(one("infra/iam/a.tf", '+  Action = "s3:PutObject", Resource = "arn:aws:s3:::reports/*"'))["lane"] == "REVIEW"


def test_model_only_tightens():
    concern = [{"path": "p", "quote": "q", "risk": "r"}]
    assert review.apply("MERGE", concern) == "REVIEW"
    assert review.apply("BLOCK", []) == "BLOCK"
    assert review.apply("BLOCK", concern) == "BLOCK"


def test_model_quote_must_exist():
    p = BY_ID["PR-201"]
    good, bad = review.validate(p, '{"concerns":[{"quote":"db.diary.where(member_id=member_id)","risk":"no owner check"},{"quote":"drop table","risk":"x"}]}')
    assert len(good) == 1 and len(bad) == 1


def test_clawback_probes_all_refused():
    s = phases.State()
    assert phases.may_auto_merge(s, "MERGE", ["web/a.tsx"]) and all(phases.can_use(s, t) for t in s.tokens)
    assert not phases.view(s)["eligible"]
    steps = phases.clawback(s, "test")
    assert all(x["passed"] for x in steps) and s.phase == 0 and not s.queued
    assert not any(phases.can_use(s, t) for t in s.tokens)


def test_api_clawback_is_per_session_and_holds_merges():
    a, b = {"x-session": "a"}, {"x-session": "b"}
    assert client.get("/api/prs/PR-208", headers=a).json()["merges_itself"]
    client.post("/api/clawback", headers=a)
    assert not client.get("/api/prs/PR-208", headers=a).json()["merges_itself"]
    assert client.get("/api/prs/PR-208", headers=b).json()["merges_itself"]
    client.post("/api/reset", headers=a)
    assert client.get("/api/phases", headers=a).json()["phase"] == 2


def test_api_paste_and_offline_review(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    body = {"path": "api/routes/m.py", "diff": '+@router.get("/members/{member_id}/x")\n+def x(member_id): return 1'}
    assert client.post("/api/check", json=body).json()["lane"] == "BLOCK"
    r = client.post("/api/review", json={"id": "PR-201"}).json()
    assert "rules stand alone" in r["source"] and r["lane_after"] == "BLOCK"
    assert client.get("/api/prs/nope").status_code == 404
    assert client.get("/health").json()["ok"]
    assert client.get("/").status_code == 200


def test_busy_gateway_is_retried_then_reported(monkeypatch):
    calls = []

    def busy(*a, **k):
        calls.append(1)
        raise review.llm.LimitReached

    monkeypatch.setattr(review.llm, "chat", busy)
    monkeypatch.setattr(review, "RETRY_S", 0)
    assert "busy" in review.review(BY_ID["PR-201"])["source"] and len(calls) == 3


def test_unescaped_quotes_from_a_small_model_still_parse():
    reply = '{"concerns":[{"quote":"@router.get("/members/{member_id}/diary/export")\\ndef export_diary(","risk":"no owner check"}]}'
    good, bad = review.validate(BY_ID["PR-201"], reply)
    assert good[0]["quote"] == '@router.get("/members/{member_id}/diary/export")' and not bad
    assert review.validate(BY_ID["PR-201"], '{"concerns": []}') == ([], [])
    assert review.validate(BY_ID["PR-201"], "looks fine")[1]
