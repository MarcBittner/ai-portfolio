"""The guided path and the ways it can go wrong, through the real API."""
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from fluxtie import agent, sample
from fluxtie.checks import check
from fluxtie.ledger import Books
from fluxtie.main import app

client = TestClient(app, raise_server_exceptions=False)
FEES = sample.FEES
OK = {"allowed": sample.ALLOWED, "threshold": sample.THRESHOLD}


def ask(path, **body):
    return client.post(f"/api/{path}", json=body)


def state(account, **body):
    r = ask("board", **body).json()
    return next(a for a in r["accounts"] if a["account"] == account)


def rules(account, books=None):
    return agent.rule_draft(books or Books(sample.LINES), account, sample.ALLOWED)


def test_the_first_screen_shows_a_draft_whose_total_ties_and_which_is_still_wrong():
    s = state(FEES, drafts={FEES: sample.FLUENT_DRAFT})
    # 27,800 more legal, 18,600 interim staff gone, 19,500 consultant, 240 notary = 28,940
    assert s["change"] == 28940_00 and s["status"] == "refused"
    failed = {c["id"]: c["problems"] for c in s["result"]["checks"] if not c["ok"]}
    assert set(failed) == {"amounts", "hidden", "kind", "reason", "words"}
    assert "Tally Interim Staff" in " ".join(failed["hidden"]) and "Oakline Consulting" in " ".join(failed["hidden"])


@pytest.mark.parametrize("account", sorted({x.account for x in sample.LINES}))
def test_the_rules_always_write_a_draft_that_passes(account):
    r = check(Books(sample.LINES), account, rules(account), **OK)
    assert r["ok"], r["checks"]


def test_what_each_account_needs():
    drafts = {a: rules(a) for a in Books(sample.LINES).accounts}
    got = {a["account"]: a["status"] for a in ask("board", drafts=drafts).json()["accounts"]}
    assert got == {sample.FEES: "question", sample.RENT: "error", sample.CLOUD: "question", sample.TRAVEL: "error",
                   sample.MARKETING: "error", sample.PAY: "question", sample.SOFTWARE: "quiet", sample.INSURANCE: "error"}


def test_small_net_change_with_two_large_moves_still_needs_an_explanation():
    s = state(sample.CLOUD)
    assert s["change"] == 2600_00 and s["why_needed"] == "netting" and s["status"] == "todo"


@pytest.mark.parametrize(("account", "after"), [(sample.RENT, 0), (sample.INSURANCE, 0), (sample.TRAVEL, 900_00)])
def test_correcting_entry_repairs_the_balance_once(account, after):
    entry = state(account, drafts={account: rules(account)})["entry"]
    fixed = state(account, drafts={account: rules(account)}, extra=entry["lines"])
    assert fixed["change"] == after and fixed["status"] == "quiet"
    assert ask("board", extra=entry["lines"] * 2).status_code == 422


def test_moving_a_cost_back_repairs_both_accounts():
    entry = state(sample.MARKETING, drafts={sample.MARKETING: rules(sample.MARKETING)})["entry"]
    assert entry["debit"] == sample.MARKETING and entry["credit"] == sample.TRAVEL
    assert state(sample.MARKETING, extra=entry["lines"])["change"] == 600_00
    assert state(sample.TRAVEL, extra=entry["lines"])["change"] == 900_00


def test_answer_sign_and_reopen_when_a_late_bill_arrives():
    base = {"drafts": {FEES: rules(FEES)}}
    s = state(FEES, **base)
    assert s["status"] == "question" and s["seal"] is None
    assert [q["party"] for q in s["questions"]] == ["Tally Interim Staff"]
    base["answers"] = {FEES: {"Tally Interim Staff": "The interim controller left when the new hire started."}}
    ready = state(FEES, **base)
    assert ready["status"] == "ready"
    base["signed"] = {FEES: ready["seal"]}
    assert state(FEES, **base)["status"] == "signed"
    late = state(FEES, **base, extra=[client.get("/api/sample").json()["late_bill"]])
    assert late["status"] == "reopened" and "8,700" in str(late["result"]["checks"])
    base["answers"] = {FEES: {"Tally Interim Staff": "Something else."}}
    assert state(FEES, **base)["status"] == "reopened"


def test_blank_answer_does_not_count():
    assert state(FEES, drafts={FEES: rules(FEES)}, answers={FEES: {"Tally Interim Staff": "  "}})["status"] == "question"


def chat_of(*answers):
    left, seen = list(answers), []

    def chat(messages, seconds):
        seen.append(messages)
        a = left.pop(0)
        if isinstance(a, Exception):
            raise a
        return a, "test model"
    chat.seen = seen
    return chat


def test_model_gets_the_problems_back_and_repairs():
    chat = chat_of(json.dumps(sample.FLUENT_DRAFT), "Here it is: " + json.dumps(rules(FEES)))
    r = agent.write(Books(sample.LINES), FEES, **OK, chat=chat)
    assert r["model"] and [t["ok"] for t in r["trail"]] == [False, True]
    assert "Oakline Consulting" in chat.seen[1][-1]["content"]


@pytest.mark.parametrize("answers", [
    [json.dumps(sample.FLUENT_DRAFT)] * 2, ["no json", '{"drivers": 5}'], [None, "[]"],
    [httpx.ConnectError("gone")], [RuntimeError("offline")], ["{}", httpx.ReadTimeout("slow")],
])
def test_rules_take_over_when_the_model_fails(answers):
    r = agent.write(Books(sample.LINES), FEES, **OK, chat=chat_of(*answers))
    assert not r["model"] and r["trail"][-1]["ok"] and "Fixed rules" in r["by"]


def test_no_model_connected(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert "No model is connected" in ask("draft", account=FEES).json()["by"]


def test_dead_address(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = ask("draft", account=FEES)
    assert r.status_code == 200 and "did not answer" in r.json()["by"]


@pytest.mark.parametrize("account", [a for a in sorted({x.account for x in sample.LINES}) if a != sample.SOFTWARE])
def test_every_broken_draft_is_stopped(account):
    r = ask("drill", account=account, draft=rules(account)).json()
    assert len(r) >= 8 and all(x["caught"] for x in r), r


def test_drill_refuses_a_draft_that_is_already_wrong():
    assert ask("drill", account=FEES, draft=sample.FLUENT_DRAFT).status_code == 422


def test_other_agents_can_use_the_same_check():
    f = client.get("/api/sample-file")
    assert f.headers["cache-control"] == "private, no-store"
    r = ask("check", csv=f.text, account=FEES, draft=sample.FLUENT_DRAFT)
    assert r.json()["ok"] is False
    assert ask("check", csv=f.text, account="nope").status_code == 422
    assert ask("board", csv="x" * 4_100_000).status_code == 413
    assert ask("board", threshold=0).json()["detail"].startswith("Explain changes from")


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_the_request_to_the_model_is_the_openai_shape(monkeypatch):
    sent = {}

    def post(url, json, headers, timeout):
        sent.update(url=url, json=json, headers=headers)
        reply = {"model": "m1", "choices": [{"message": {"content": sent_draft}}]}
        return httpx.Response(200, json=reply, request=httpx.Request("POST", url))
    sent_draft = json.dumps(rules(FEES))
    monkeypatch.setattr(agent.httpx, "post", post)
    for key, value in {"LLM_GATEWAY_URL": "http://gate/", "LLM_MODEL": "m1", "LLM_API_KEY": "k"}.items():
        monkeypatch.setenv(key, value)
    r = ask("draft", account=FEES).json()
    assert r["model"] and r["by"] == "m1"
    assert sent["url"] == "http://gate/v1/chat/completions" and sent["json"]["model"] == "m1"
    assert sent["headers"]["authorization"] == "Bearer k" and "Brightwater Legal" in sent["json"]["messages"][1]["content"]
