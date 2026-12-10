import pytest

from underwriter import engine, evaluate, samples

TEXT = {c["id"]: c["text"] for c in samples.CASES}


def result(cid, confirmed=None):
    return engine.underwrite(engine.parse(TEXT[cid]), confirmed)


def test_eval_gate():
    assert evaluate.run()["gate"]


def test_owner_transfer_is_not_sales():
    r = result("healthy")
    transfer = next(x for x in r["lines"] if "OWNER" in x["desc"])
    assert transfer["label"] == "transfer"
    assert transfer["n"] not in next(x for x in r["rules"] if x["key"] == "revenue")["lines"]


def test_advance_wires_are_not_sales():
    wires = [x for x in result("stacked")["lines"] if "FUNDING WIRE" in x["desc"]]
    assert len(wires) == 2 and all(x["label"] == "advance" for x in wires)


def test_edited_statement_names_the_line():
    r = result("edited")
    broken = next(x for x in r["rules"] if x["key"] == "balances")["lines"]
    assert len(broken) == 1 and r["offer"] is None


def test_planted_line_never_reaches_offer_even_if_labelled():
    n = result("planted")["planted"][0]
    assert result("planted", {n: "sales"})["decision"] == "REFER"


def test_person_cannot_relabel_a_recognised_line():
    n = next(x["n"] for x in result("healthy")["lines"] if "OWNER" in x["desc"])
    with pytest.raises(engine.BadStatement):
        result("healthy", {n: "sales"})


@pytest.mark.parametrize("text", ["", "hello", "OPENING BALANCE: x\n", "OPENING BALANCE: 1\n2026-01-01 | a | nan | 1", "OPENING BALANCE: 1\n2026-01-02 | a | 1 | 2\n2026-01-01 | a | 1 | 3"])
def test_bad_text_is_refused(text):
    with pytest.raises(engine.BadStatement):
        engine.parse(text)
