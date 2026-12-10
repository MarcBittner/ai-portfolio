import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from orderpreview import audit, evals, intent, llm, preview
from orderpreview.desk import RATE_LIMIT, Desk, Refused


def ask(desk, text, role="trader"):
    return list(desk.ask(text, use_model=False, role=role))[-1]


def test_preview_is_deterministic():
    a, b = ask(Desk(), "buy 100 NOVA at 41.60"), ask(Desk(), "buy 100 NOVA at 41.60")
    assert a["preview"] == b["preview"]
    assert a["preview"]["notional"] == 415_200
    assert a["preview"]["allowed"]


def test_concurrent_retries_send_one_order():
    d = Desk()
    ev = ask(d, "buy 100 NOVA")
    with ThreadPoolExecutor(8) as pool:
        h = ev["preview"]["hash"]
        out = list(pool.map(lambda _: d.confirm("pv-1", h, "trader"), range(20)))
    assert len({o["order_id"] for o in out}) == 1
    assert sum(not o["replayed"] for o in out) == 1
    assert d.account.positions["NOVA"] == 400


def test_expired_preview_is_refused():
    now = [0.0]
    d = Desk(clock=lambda: now[0])
    ev = ask(d, "buy 100 NOVA")
    now[0] = 10_000
    with pytest.raises(Refused) as e:
        d.confirm("pv-1", ev["preview"]["hash"], "trader")
    assert e.value.code == "expired"


def test_second_preview_goes_stale_after_first_fill():
    d = Desk()
    a, b = ask(d, "buy 100 NOVA"), ask(d, "buy 200 NOVA")
    d.confirm(a["preview_id"], a["preview"]["hash"], "trader")
    with pytest.raises(Refused) as e:
        d.confirm(b["preview_id"], b["preview"]["hash"], "trader")
    assert e.value.code == "account_changed"


def test_resting_order_reserves_and_cancel_releases():
    d = Desk()
    before = d.state()["buying_power"]
    ev = ask(d, "buy 50 NOVA limit 40")
    assert d.confirm("pv-1", ev["preview"]["hash"], "trader")["status"] == "working"
    assert d.state()["buying_power"] == before - 200_000
    assert d.cancel("pv-1", "trader")["status"] == "cancelled"
    assert d.state()["buying_power"] == before


def test_filled_order_cannot_be_cancelled():
    d = Desk()
    ev = ask(d, "buy 10 NOVA")
    d.confirm("pv-1", ev["preview"]["hash"], "trader")
    with pytest.raises(Refused):
        d.cancel("pv-1", "trader")


def test_replay_passes_and_catches_edits():
    d = Desk()
    ev = ask(d, "buy 100 NOVA")
    d.confirm("pv-1", ev["preview"]["hash"], "trader")
    assert audit.replay(d.log.entries)["ok"]
    d.log.entries[0]["data"]["preview"]["order"]["qty"] = 1
    assert not audit.replay(d.log.entries)["ok"]


def test_broken_feed_retries_then_uses_backup():
    d = Desk()
    d.feed_down = True
    details = [e.get("detail", "") for e in d.ask("buy 10 NOVA", False, "trader")]
    assert sum("timed out" in x for x in details) == 2
    assert any("backup feed" in x for x in details)


def test_rate_limit():
    d = Desk()
    for _ in range(RATE_LIMIT):
        d.allow_request()
    with pytest.raises(Refused):
        d.allow_request()


def test_model_answer_used_only_when_grounded(monkeypatch):
    def fake(reply):
        return lambda *a, **k: llm.Reply(json.dumps(reply), "free", "m", "")

    monkeypatch.setattr(llm, "chat", fake({"side": "buy", "qty": 100, "symbol": "NOVA"}))
    assert intent.read("buy 100 NOVA", {}, True)[1] == "free: m"
    monkeypatch.setattr(llm, "chat", fake({"side": "buy", "qty": 900, "symbol": "NOVA"}))
    order, source, why = intent.read("buy 100 NOVA", {}, True)
    assert (order["qty"], source) == (100, "rules parser")
    assert "rejected" in why


def test_money():
    assert preview.money(-123_456) == "-$1,234.56"


def test_eval_gate_passes():
    r = evals.run()
    assert r["gate"] == "PASS", [c for c in r["cases"] if not c["pass"]]


@pytest.mark.parametrize("guard", evals.GUARDS)
def test_every_safeguard_has_a_case_that_needs_it(guard):
    assert evals.run(frozenset({guard}))["gate"] == "FAIL"
