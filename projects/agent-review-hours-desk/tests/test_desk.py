"""The sample week, step by step, through the real addresses."""
import threading
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from reviewhours import main, reviewer
from reviewhours.main import MAX_BODY, create_app


@pytest.fixture
def client(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    reviewer.forget()
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<h1>page</h1>")
    (tmp_path / "404.html").write_text("<h1>There is no page at this address</h1>")
    (tmp_path / "assets" / "a.js").write_text("1")
    return TestClient(create_app(tmp_path))


@pytest.fixture
def body(client):
    s = client.get("/api/sample").json()
    return {"tables": s["tables"], "today": s["today"], "version": s["version"], "limit": s["limit"], "hours": {}}


def plan(client, body, **change):
    r = client.post("/api/plan", json={**body, **change})
    assert r.status_code == 200, r.text
    return r.json()


def with_test(client, body):
    areas = client.post("/api/known-bug-test").json()["areas"]
    rows = "".join(f"5,{a},{n['caught']},{n['missed']},{n['false_alarms']}\n" for a, n in areas.items())
    return {**body, "version": "5", "tables": {**body["tables"], "tests": body["tables"]["tests"] + rows}}


def counts(p):
    return {k: sum(d["kind"] == k for d in p["decisions"]) for k in ("person", "agent", "wait")}


def test_the_week_as_it_opens(client, body):
    p = plan(client, body)
    assert counts(p) == {"person": 10, "agent": 14, "wait": 1}
    assert (p["need_hours"], p["have_hours"]) == (29.5, 14)
    assert p["held"] == [] and p["missing"] == {}
    assert p["catch"] == {"full": [8, 9], "quick": [1, 8]}
    ways = p["ways"]
    assert [round(ways[k]["repair_days"]) for k in ("everything", "trust", "plan")] == [17, 22, 8]


def test_a_new_version_takes_the_agents_word_away_and_the_test_gives_part_of_it_back(client, body):
    new = plan(client, body, version="5")
    assert counts(new) == {"person": 11, "agent": 3, "wait": 11}
    assert new["held"] == ["Vocal plug-in 6.2"]
    tested = plan(client, with_test(client, body))
    assert counts(tested) == {"person": 10, "agent": 11, "wait": 4}
    enough = [a["name"] for a in tested["areas"] if a["word"]]
    assert enough == ["Installer", "Web audio", "Preset browser"]
    assert tested["missing"] == {"DSP lead": 1.0}
    more = plan(client, {**with_test(client, body), "hours": {"DSP lead": 5}})
    assert more["held"] == [] and counts(more)["wait"] == 3


def test_a_lower_limit_sends_more_to_people(client, body):
    assert counts(plan(client, body, limit=0.2))["wait"] > counts(plan(client, body))["wait"]


def test_the_update_says_what_is_asked_and_what_it_costs(client, body):
    text = plan(client, with_test(client, body))["update"]
    assert "Decision needed: 1 more hour from DSP lead" in text
    assert "stood in" not in text
    text = plan(client, with_test(client, body), stand_in=True)["update"]
    assert "fixed rules stood in for the agent" in text
    text = plan(client, with_test(client, body))["update"]
    assert "caught 21 of 42" in text and "C-41" in text
    text = plan(client, body)["update"]
    assert "No decision needed" in text


def test_a_release_that_hours_cannot_save_is_said_plainly(client, body):
    tables = {**body["tables"], "people": body["tables"]["people"].replace("DSP lead,Real-time audio; Pitch model", "DSP lead,Pitch model")}
    p = plan(client, {**body, "tables": tables})
    assert p["held"] == ["Vocal plug-in 6.2"] and p["missing"] is None
    assert "More hours cannot fix this" in p["update"]


def test_faults_come_back_with_their_place(client, body):
    r = client.post("/api/plan", json={**body, "tables": {**body["tables"], "people": "name,areas,hours\nBo,Drums,2"}})
    assert r.status_code == 422
    assert r.json()["faults"] == [{"table": "people", "line": 2, "text": "Drums is not in the areas table"}]


@pytest.mark.parametrize("change", [{"today": "soon"}, {"limit": -1}, {"limit": 1e9}, {"version": ""}, {"hours": {"DSP lead": 999}},
                                    {"hours": {"DSP lead": None}}, {"tables": {}}, {"tables": 3}, {"version": "x" * 99}])
def test_wrong_input_is_refused_in_words(client, body, change):
    r = client.post("/api/plan", json={**body, **change})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_size_and_methods(client):
    assert client.post("/api/plan", content=b"x" * (MAX_BODY + 1)).status_code == 413
    assert client.post("/api/plan", content=b"{").status_code == 422
    assert client.get("/api/plan").status_code in (404, 405)


def test_pages_and_headers(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]
    assert client.get("/api/sample").headers["cache-control"] == "private, no-store"
    assert "no page" in client.get("/nowhere").text


def test_a_full_desk_still_gets_an_answer(client):
    """80 changes and 15 people that nearly all fit each other are the hardest input the limits allow."""
    areas = "area,repair_days,always_a_person\n" + "".join(f"A{i},{i + 1},no\n" for i in range(20))
    names = "; ".join(f"A{i}" for i in range(20))
    people = "name,areas,hours\n" + "".join(f"P{i},{names},{3 + i % 4}\n" for i in range(15))
    changes = "id,title,area,author,agent,minutes,release,blocks_release\n" + "".join(
        f"C{i},T,A{i % 20},P{i % 15},pass,{37 + (i * 13) % 83},R,{'yes' if i % 3 else 'no'}\n" for i in range(80))
    s = client.get("/api/sample").json()["tables"]
    r = client.post("/api/plan", json={"tables": {"areas": areas, "people": people, "changes": changes,
                                                  "reviews": s["reviews"].split("\n")[0], "tests": s["tests"].split("\n")[0]},
                                       "today": "2027-01-11", "version": "1", "limit": 0.4, "hours": {}})
    assert r.status_code == 200, r.text
    p = r.json()
    assert sum(d["kind"] == "person" for d in p["decisions"]) > 20
    for person in p["people"]:
        assert person["used"] <= person["hours"] + 1e-9


def test_two_visitors_do_not_mix(client, body):
    got = {}
    each = [threading.Thread(target=lambda v=v: got.update({v: counts(plan(client, body, version=v))["wait"]})) for v in ("4", "5")]
    for t in each:
        t.start()
    for t in each:
        t.join()
    assert got == {"4": 1, "5": 11}


def test_a_model_run_is_kept_for_the_next_visitor(client, monkeypatch):
    calls = []

    def post(url, **kw):
        calls.append(url)
        ids = [c.id for c in reviewer.CASES if f"### {c.id}\n" in kw["json"]["messages"][1]["content"]]
        text = '{"findings": [%s]}' % ",".join('{"id": "%s", "line": 0, "reason": ""}' % i for i in ids)
        return httpx.Response(200, json={"choices": [{"message": {"content": text}}]}, request=httpx.Request("POST", url))
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    monkeypatch.setattr(httpx, "post", post)
    first, second = client.post("/api/known-bug-test").json(), client.post("/api/known-bug-test").json()
    assert first == second and first["by"] == "model" and len(calls) == 7


def test_one_thread_does_all_the_searching(client, body, monkeypatch):
    """The solver keeps memory for each thread that calls it. With many threads the container ran out of its 256 MB."""
    seen, real = set(), main.answer

    def watched(*a):
        seen.add(threading.get_ident())
        return real(*a)
    monkeypatch.setattr(main, "answer", watched)
    each = [threading.Thread(target=plan, args=(client, body)) for _ in range(6)]
    for t in each:
        t.start()
    for t in each:
        t.join()
    assert len(seen) == 1
