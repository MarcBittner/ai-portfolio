"""The sample morning, decided by hand before the code existed."""

from doubtdesk.actions import act
from doubtdesk.rules import view
from doubtdesk.sample import workspace

BEFORE = {
    "M-01": "ask",  # Halden Freight: the billing customer Halden Group Holdings may be the same company
    "M-02": "feed", "M-03": "feed", "M-05": "feed", "M-09": "feed", "M-12": "feed",
    "M-04": "no",  # Tessaly is a customer, this is a cold intro
    "M-06": "rep",  # Pellworth has an open deal
    "M-07": "send",  # Quillon Energy: the similar account changes nothing
    "M-08": "ask",  # Mirefield: another company's plan carries its CRM id
    "M-10": "no",  # Brackwater expansion waits for its renewal message
    "M-11": "no",  # Anselm: unsubscribed
    "M-13": "no",  # Sunderby: written to on 9 January
    "M-14": "send",
}
AFTER_SYNC = {**BEFORE, "M-02": "no", "M-03": "send", "M-05": "send", "M-09": "send", "M-12": "ask"}


def statuses(ws):
    return {m["id"]: m["status"] for m in view(ws)["messages"]}


def test_the_morning_before_and_after_the_support_sync():
    ws = workspace()
    assert statuses(ws) == BEFORE
    assert view(ws)["doubts"] == {"found": 7, "matter": 3}
    ws, note = act(ws, {"do": "sync", "feed": "support"})
    assert "2 new rows" in note
    assert statuses(ws) == AFTER_SYNC


def test_the_cold_intro_becomes_a_renewal():
    ws, _ = act(workspace(), {"do": "sync", "feed": "support"})
    q = next(m for m in view(ws)["messages"] if m["id"] == "M-01")["question"]
    ws, _ = act(ws, {"do": "answer", "a": q["a"], "b": q["b"], "same": True})
    m = next(m for m in view(ws)["messages"] if m["id"] == "M-01")
    assert (m["status"], m["better"]) == ("no", "renew")
    ws, _ = act(ws, {"do": "switch", "message": "M-01", "play": "renew"})
    m = next(m for m in view(ws)["messages"] if m["id"] == "M-01")
    assert m["status"] == "send"
    assert "20 February 2027" in m["draft"] and "120 TB" in m["draft"]
