import sqlite3

import pytest

from lateship import store


def find(client):
    return client.post("/api/find").json()["proposal"]


def yes(client, proposal, version=None):
    return client.post("/api/yes", json={"proposal": proposal["id"], "yes": True},
                       headers={"If-Match": f'"{proposal["version"] if version is None else version}"'})


def dump(app):
    with sqlite3.connect(app.state.db_path) as db:
        rows = {t: db.execute(f"select * from {t} order by rowid").fetchall()
                for t in ("orders", "robots", "plan", "shop", "decisions")}
        # "seen" moves with every look and is not part of the record.
        rows["copies"] = db.execute("select id, version, late from copies order by rowid").fetchall()
        return rows


def test_nothing_moves_until_yes_then_all_five_things_change(client, app):
    before = dump(app)
    proposal = find(client)
    assert dump(app) == before
    assert proposal["sentence"] == ("Five of eight robots stop. Say yes to two motor sets by air for $380 "
                                    "and all eight still ship on the promised day.")
    assert yes(client, proposal).status_code == 200
    decision = client.get("/api/state").json()["decision"]
    assert [c["what"] for c in decision["changes"]] == [
        "Purchase order", "Plan of the shop", "Cost of the motor sets", "What the customer reads"]
    assert decision["by"] and decision["at"].startswith("Mon 4 Jan") and decision["known"]
    assert dump(app) != before


def test_each_mail_gives_another_answer(client):
    want = {2: "wait", 5: "air", 10: "K"}
    for late, key in want.items():
        client.post("/api/mail", json={"late": late})
        assert find(client)["choice"] == key


def test_yes_is_refused_without_a_version_or_without_a_yes(client, app):
    proposal = find(client)
    before = dump(app)
    assert client.post("/api/yes", json={"proposal": proposal["id"], "yes": True}).status_code == 428
    refused = client.post("/api/yes", json={"proposal": proposal["id"]},
                          headers={"If-Match": f'"{proposal["version"]}"'})
    assert refused.status_code == 422
    assert dump(app) == before


def test_another_mail_in_between_refuses_the_old_yes_and_says_why(client):
    proposal = find(client)
    client.post("/api/mail", json={"late": 10})
    refused = yes(client, proposal)
    assert refused.status_code == 412
    assert "10 working days late, not 5" in refused.json()["message"]
    assert client.get("/api/state").json()["decision"] is None
    assert yes(client, find(client)).status_code == 200


def test_a_quote_that_ran_out_in_between_refuses_the_yes(client, app):
    client.post("/api/mail", json={"late": 10})
    proposal = find(client)
    with sqlite3.connect(app.state.db_path) as db:
        db.execute("update quotes set valid_until = -1 where key = 'K'")
    refused = yes(client, proposal)
    assert refused.status_code == 412 and "maker K" in refused.json()["message"]


def test_pressing_twice_orders_once(client, app):
    proposal = find(client)
    assert yes(client, proposal).json()["already"] is False
    once = dump(app)
    again = yes(client, proposal)
    assert again.status_code == 200 and again.json()["already"] is True
    assert dump(app) == once


def test_a_second_person_who_was_faster_wins(client):
    first, second = find(client), find(client)
    yes(client, first)
    refused = yes(client, second)
    assert refused.status_code == 412 and "already ordered" in refused.json()["message"]


def test_a_break_in_the_middle_changes_nothing(client, app, monkeypatch):
    proposal = find(client)
    before = dump(app)

    def broken(*args, **kwargs):
        raise sqlite3.OperationalError("the disk failed")

    monkeypatch.setattr(store, "write_customer_day", broken)
    with pytest.raises(sqlite3.OperationalError):
        yes(client, proposal)
    assert dump(app) == before
    monkeypatch.undo()
    assert yes(client, proposal).status_code == 200


def test_the_agent_can_read_and_propose_but_has_no_way_to_order(client, app):
    tools = client.get("/api/agent/tools").json()["tools"]
    assert tools == ["read_mail", "read_record", "propose"]
    proposal = client.post("/api/agent/tool", json={"tool": "propose"}).json()["result"]
    before = dump(app)
    for name in ("order", "yes", "order_parts"):
        assert client.post("/api/agent/tool", json={"tool": name, "args": {"proposal": proposal["id"]}}
                           ).status_code == 403
    assert dump(app) == before


def test_each_visitor_has_an_own_copy_and_start_over_brings_back_the_first_view(client, app):
    first = client.get("/api/state").json()
    yes(client, find(client))
    from fastapi.testclient import TestClient
    with TestClient(app) as other:
        assert other.get("/api/state").json()["decision"] is None
    assert client.post("/api/mail", json={"late": 10}).status_code == 409
    again = client.post("/api/reset").json()
    assert again["decision"] is None and again["late"] == first["late"] == 5
    assert again["plan_ready"] == first["plan_ready"] and again["version"] > first["version"]


def test_health(client):
    assert client.get("/health").status_code == 200
