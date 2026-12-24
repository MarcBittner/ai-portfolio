import pytest

from showchange import check, model, plan, reader, sample


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    model._cache.clear()
    model._recent.clear()


@pytest.fixture
def world():
    w = sample.seed()
    for r in w.requests:
        order = w.orders[r.order]
        r.reading = check.finish(reader.read(r.text, order), r.text, order)
        r.plan = plan.make(w, r)
    return w


@pytest.fixture
def ask_for(world):
    """Reads and plans one sentence on one order of the sample week."""
    def go(order_id: str, text: str, sender: str = ""):
        r = world.requests[0].model_copy(deep=True)
        order = world.orders[order_id]
        r.id, r.order, r.text, r.sender = "T", order_id, text, sender or order.contact
        r.reading = check.finish(reader.read(text, order), text, order)
        r.plan = plan.make(world, r)
        return r
    return go
