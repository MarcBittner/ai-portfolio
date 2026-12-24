import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from spendplan import main
from spendplan.store import Store

client = TestClient(main.app)
WS = "visitor-0001"


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(main, "store", Store())


def plan(ws=WS):
    return client.get(f"/api/plans/{ws}").json()


def held(ws=WS):
    root = ET.fromstring(client.get(f"/api/plans/{ws}/commitments.xml").text)
    return root, {
        (int(line.get("id")), int(m.get("n"))): int(m.get("obligated")) + int(m.get("committed"))
        for line in root for m in line
    }


def publish(p, cells, ws=WS, draft=None):
    body = {"epoch": p["epoch"], "revision": p["revision"], "analyst": "Budget analyst",
            "note": "test", "cells": cells, "draft": draft or uuid4().hex}
    return client.post(f"/api/plans/{ws}/publish", json=body)


def free_cell(p, amounts):
    """An open month with room above what is held."""
    return next((i, m) for i, row in enumerate(p["values"]) for m in range(p["closed"], 12)
                if row[m] - amounts.get((i, m), 0) > 1000)


def test_sample_starts_with_one_office_over_its_new_allotment():
    p = plan()
    for office, limits in p["allotments"].items():
        rows = [r for line, r in zip(p["lines"], p["values"], strict=True) if line[0] == office]
        over = [sum(sum(r[: q * 3 + 3]) for r in rows) - limits[q] for q in range(4)]
        assert over[3] == 1_200_000 if office == "Field Operations" else max(over) <= 0
    _, amounts = held()
    assert all(p["values"][i][m] >= a for (i, m), a in amounts.items())


def test_publish_moves_the_revision_and_keeps_the_note():
    p, (_, amounts) = plan(), held()
    i, m = free_cell(p, amounts)
    done = publish(p, [[i, m, p["values"][i][m] - 1000]])
    assert done.status_code == 200 and done.json()["revision"] == 2
    after = plan()
    assert after["values"][i][m] == p["values"][i][m] - 1000
    assert after["history"][-1]["note"] == "test" and after["history"][-1]["cells"] == 1


def test_stale_publish_changes_nothing_even_when_no_cell_overlaps():
    p, (_, amounts) = plan(), held()
    i, m = free_cell(p, amounts)
    assert client.post(f"/api/plans/{WS}/second-analyst").status_code == 200
    refused = publish(p, [[i, m, p["values"][i][m] - 1000]])
    assert refused.status_code == 409
    assert refused.json()["revision"] == 2 and refused.json()["same_run"] is True
    assert plan()["values"][i][m] == p["values"][i][m]
    assert publish(plan(), [[i, m, p["values"][i][m] - 1000]]).status_code == 200


def test_the_server_refuses_a_plan_below_held_money():
    p, (_, amounts) = plan(), held()
    (i, m), amount = next((k, a) for k, a in amounts.items() if k[1] >= p["closed"] and a > 0)
    refused = publish(p, [[i, m, amount - 1]])
    assert refused.status_code == 422
    assert refused.json()["breaks"] == [{"kind": "held", "line": i, "month": m, "amount": 1}]
    assert plan()["revision"] == 1


def test_second_analyst_moves_money_forward_and_commits_it():
    before, after_meta = plan(), client.post(f"/api/plans/{WS}/second-analyst").json()
    after = plan()
    diff = {(i, m): b - a for i, (ra, rb) in enumerate(zip(before["values"], after["values"], strict=True))
            for m, (a, b) in enumerate(zip(ra, rb, strict=True)) if a != b}
    assert sorted(diff.values()) == [-380_000, 380_000]
    cell = max(diff, key=diff.get)
    root, amounts = held()
    assert amounts[cell] == after["values"][cell[0]][cell[1]]
    assert int(root.get("revision")) == after_meta["revision"] == 2
    assert client.post(f"/api/plans/{WS}/second-analyst").status_code == 409


def test_ten_publishes_at_once_let_exactly_one_through():
    p, (_, amounts) = plan(), held()
    i, m = free_cell(p, amounts)
    with ThreadPoolExecutor(10) as pool:
        codes = list(pool.map(lambda n: publish(p, [[i, m, p["values"][i][m] - n]]).status_code, range(1, 11)))
    assert sorted(codes) == [200] + [409] * 9


def test_sending_the_same_draft_twice_publishes_it_once():
    p, (_, amounts) = plan(), held()
    i, m = free_cell(p, amounts)
    cells = [[i, m, p["values"][i][m] - 1000]]
    assert publish(p, cells, draft="draft-0001").json()["revision"] == 2
    again = publish(p, cells, draft="draft-0001")
    assert again.status_code == 200 and again.json()["revision"] == 2
    assert publish(p, cells, draft="draft-0002").status_code == 409


def test_restart_makes_an_old_draft_stale_instead_of_losing_it(monkeypatch):
    p, (_, amounts) = plan(), held()
    i, m = free_cell(p, amounts)
    monkeypatch.setattr(main, "store", Store())
    refused = publish(p, [[i, m, p["values"][i][m] - 1000]])
    assert refused.status_code == 409 and refused.json()["same_run"] is False


def test_visitors_do_not_see_each_other_and_reset_is_local():
    client.post(f"/api/plans/{WS}/second-analyst")
    assert plan("visitor-0002")["revision"] == 1
    client.post("/api/plans/visitor-0002/reset")
    assert plan()["revision"] == 2
    old = plan()
    client.post(f"/api/plans/{WS}/reset")
    assert plan()["revision"] == 1
    assert publish(old, [[0, 11, 1]]).status_code == 409


@pytest.mark.parametrize("cells", [
    [[9999, 5, 1]], [[-1, 5, 1]], [[0, 12, 1]], [[0, 5, -1]], [[0, 5, 1.5]], [[0, 5]], [],
    [[0, 5, 1], [0, 5, 2]],
])
def test_malformed_cells_are_refused(cells):
    assert publish(plan(), cells).status_code == 422


def test_bad_workspace_oversized_body_and_eviction():
    assert client.get("/api/plans/a").status_code == 422
    assert client.post(f"/api/plans/{WS}/publish", content=b"x" * 2_000_001).status_code == 413
    small = Store(limit=2)
    for ws in ("aaaaaaaa", "bbbbbbbb", "cccccccc"):
        small.get(ws)
    assert len(small) == 2


def test_health():
    assert client.get("/health").json() == {"status": "ok"}
