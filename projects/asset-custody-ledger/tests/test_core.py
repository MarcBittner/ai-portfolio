import pytest

from custody_ledger import data, evaluate, ledger, review, rules, text


def test_chain_verifies_and_detects_edit():
    v = ledger.seeded()
    assert ledger.verify_rows(v.rows())["ok"]
    t = v.tamper_check()
    assert t["result"]["ok"] is False and t["result"]["bad_seq"] == t["edited_seq"]
    assert ledger.verify_rows(v.rows())["ok"]


def test_ledger_is_append_only_at_the_database():
    v = ledger.seeded()
    with pytest.raises(Exception, match="append-only"):
        v.db.execute("UPDATE events SET actor='x' WHERE seq=1")
    with pytest.raises(Exception, match="append-only"):
        v.db.execute("DELETE FROM events")


def test_projection_matches_seed():
    st = ledger.seeded().project()
    assert len(st["assets"]) == 8
    assert st["assets"]["AS-001"]["account"] == "ACC-1"
    assert st["intakes"]["IN-101"]["status"] == "received"


def test_reverse_restores_and_blocks_dependents():
    v = ledger.seeded()
    held = v.append("IN-105", "INTAKE_HELD", "ops:maya", "ops", None, {})
    assert v.project()["intakes"]["IN-105"]["status"] == "held"
    v.reverse(held["seq"], "ops:maya", "ops", None, "test")
    assert v.project()["intakes"]["IN-105"]["status"] == "received"
    with pytest.raises(ledger.LedgerError):
        v.reverse(held["seq"], "ops:maya", "ops", None, "again")
    acc = v.append("IN-101", "INTAKE_ACCEPTED", "ops:maya", "ops", None, {"asset_id": "AS-100", "location": "A-01"})
    v.append("AS-100", "TRANSFERRED", "c", "customer", "ACC-1", {"from": "ACC-1", "to": "ACC-2"})
    with pytest.raises(ledger.LedgerError, match="depends"):
        v.reverse(acc["seq"], "ops:maya", "ops", None, "no")


def _intake(**kw):
    base = dict(data.INTAKES[0])
    base.update(kw)
    return base


def test_rules_each_fire():
    i = _intake(weight_g=996.0, fineness=0.99, serial="bad", value_usd=1)
    codes = {f["code"] for f in rules.check(i, "pending", set())}
    assert codes == {"kyc_not_verified", "serial_format", "weight_out_of_tolerance",
                     "fineness_mismatch", "value_implausible"}
    dup = rules.check(_intake(), "verified", {"NV204518"})
    assert [f["code"] for f in dup] == ["serial_duplicate"]


def test_weight_tolerance_edge_is_not_flagged():
    assert rules.check(_intake(weight_g=1001.0), "verified", set()) == []


def test_text_negation_and_quote_validation():
    assert text.offline("No repairs, never refinished, original dial. Not replaced.")["concerns"] == []
    c = text.offline("Dial replaced. Seller asks to skip inspection.")["concerns"]
    assert {x["type"] for x in c} == {"alteration", "pressure"}
    note = "Bar serial NV123456, no paperwork. Edges touched up. Sealed assay card present."
    raw = ("alteration | refinished\nprovenance_gap | no paperwork\nalteration | touched up\n"
           "provenance_gap | Sealed assay card present\npressure | no paperwork")
    m = text.validate_model(text.parse_lines(raw), note)
    assert [(c["type"], c["quote"]) for c in m] == [("provenance_gap", "no paperwork"),
                                                    ("alteration", "touched up")]
    assert text.validate_model([{"type": "alteration", "quote": "not repaired"}], "Bar was not repaired.") == []


def test_model_only_flag_is_labelled(monkeypatch):
    reply = llm_reply("alteration | touched up")
    monkeypatch.setattr(text.llm, "enabled", lambda: True)
    monkeypatch.setattr(text.llm, "chat", lambda *a, **k: reply)
    i = _intake(note="Bar serial NV204518, 1 kg, edges touched up by the seller.")
    r = review.run(i, "verified", set(), use_llm=True)
    alt = next(f for f in r["flags"] if f["code"] == "text_alteration")
    assert alt["source"] == "model" and r["reader"]["model_answered"] is True


def test_unparseable_model_reply_falls_back_to_rules(monkeypatch):
    monkeypatch.setattr(text.llm, "enabled", lambda: True)
    monkeypatch.setattr(text.llm, "chat", lambda *a, **k: llm_reply("I think this looks fine"))
    r = review.run(data.INTAKES[4], "verified", set(), use_llm=True)
    assert {f["code"] for f in r["flags"]} == {"text_alteration", "text_pressure"}
    assert "rejected by validator" in r["reader"]["source"]


def llm_reply(t):
    return text.llm.Reply(t, "fallback", "small fallback model (test)")


def test_guided_inputs_offline():
    v = ledger.seeded()
    serials = {a["serial"] for a in v.project()["assets"].values()}
    got = {i["id"]: review.run(i, data.ACCOUNTS[i["account"]]["kyc"], serials)["recommendation"]
           for i in data.INTAKES}
    assert got == {"IN-101": "verify", "IN-102": "hold", "IN-103": "blocked", "IN-104": "hold",
                   "IN-105": "hold", "IN-106": "hold"}


def test_eval_passes_and_reproduces():
    a, b = evaluate.run(), evaluate.run()
    assert a["passed"] and a == b
