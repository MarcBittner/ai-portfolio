import pytest
from fastapi.testclient import TestClient

from drill.api import app
from drill.drills import run
from drill.sale import SAFEGUARDS

client = TestClient(app)
ALL = set(SAFEGUARDS)


def failed(on):
    return {r["id"] for r in run(on)["results"] if not r["passed"]}


def test_every_safeguard_on_is_ready_to_merge():
    out = client.post("/api/drill", json={"safeguards": sorted(ALL)}).json()
    assert out["failed"] == 0 and out["verdict"] == "Ready to merge"
    for r in out["results"]:
        assert len(r["charges"]) == 1 and len(r["ledger"]) == 1


@pytest.mark.parametrize("off,breaks", [
    ("claim", {"double_tap"}),
    ("pass_key", {"lost_reply"}),
    ("fingerprint", {"new_amount"}),
    ("recover", {"lost_reply", "outage"}),
    ("mask", {"card_in_logs"}),
])
def test_each_safeguard_holds_back_its_own_failure(off, breaks):
    assert failed(ALL - {off}) == breaks


def test_nothing_on_fails_all_but_the_outage():
    assert failed(set()) == {"double_tap", "lost_reply", "new_amount", "card_in_logs"}


def test_unknown_safeguard_is_refused():
    assert client.post("/api/drill", json={"safeguards": ["x"]}).status_code == 422


def test_page_and_health():
    assert "Run the drill" in client.get("/").text
    assert client.get("/health").json() == {"ok": True}
