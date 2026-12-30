import pytest
from fastapi.testclient import TestClient

from noticefield import core
from noticefield.api import app


def answers(k, shift=0):
    model, _ = core.current()
    out = []
    for item in core.queue(model)[:k]:
        values = [c["value"] for c in item["choices"]]
        right = values.index(core.BY_ID[item["doc"]]["truth"][item["field"]])
        out.append((item["doc"], item["field"], (right + shift) % len(values)))
    return out


def test_new_layout_is_where_the_model_fails():
    _, base = core.current()
    right, n = base["admins"]["C"]
    assert right / n < 0.5
    assert base["admins"]["A"][0] == base["admins"]["A"][1]


def test_right_corrections_raise_accuracy_on_unseen_documents_and_ship():
    result = core.gate(answers(18))
    assert result["verdict"] == "SHIP"
    assert result["candidate"]["admins"]["C"][0] > result["current"]["admins"]["C"][0]


def test_careless_corrections_are_held():
    assert core.gate(answers(6, shift=1))["verdict"] == "HOLD"


def test_gate_holds_when_one_field_gets_worse_even_if_the_total_rises(monkeypatch):
    model, base = core.current()
    worse = {**base, "right": base["right"] + 5, "fields": {k: [v[0] - (k == "call.amount_due"), v[1]] for k, v in base["fields"].items()}}
    monkeypatch.setattr(core, "evaluate", lambda *a: worse)
    assert core.gate(answers(1))["verdict"] == "HOLD"


def test_no_corrections_means_nothing_to_ship():
    assert core.gate([])["verdict"] == "HOLD"


@pytest.mark.parametrize("bad", [[{"doc": "nope", "field": "amount_due", "choice": 0}],
                                 [{"doc": "new-call-C0", "field": "amount_due", "choice": 99}],
                                 [{"doc": "new-call-C0", "field": "amount_due", "choice": 0}] * 2])
def test_bad_corrections_are_refused(bad):
    assert TestClient(app).post("/api/retrain", json={"corrections": bad}).status_code == 422


def test_page_and_state_load():
    client = TestClient(app)
    assert client.get("/").status_code == 200
    assert len(client.get("/api/state").json()["queue"]) == 27
