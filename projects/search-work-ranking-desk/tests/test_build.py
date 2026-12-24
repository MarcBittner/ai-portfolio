import time

import pytest
from fastapi.testclient import TestClient

from rankdesk import ticket
from rankdesk.main import app

client = TestClient(app)


@pytest.fixture
def ws(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return client.get("/api/sample").json()


def plan(ws):
    r = client.post("/api/plan", json=ws)
    assert r.status_code == 200, r.text
    return r.json()


def req(ws, i):
    return next(r for r in ws["requests"] if r["id"] == i)


def item(out, i):
    return next(x for x in out["items"] if i in (x["id"], *x["members"]))


def test_every_request_is_on_the_list_once_and_hours_hold(ws):
    out = plan(ws)
    assert sorted(m for i in out["items"] for m in i["members"]) == sorted(r["id"] for r in ws["requests"])
    assert all(t["used"] <= t["have"] for t in out["teams"].values())
    assert [i["rank"] for i in out["items"] if i["rank"]] == list(range(1, 1 + sum(bool(i["rank"]) for i in out["items"])))


def test_small_changes_share_one_ticket(ws):
    batch = next(i for i in plan(ws)["items"] if len(i["members"]) > 1)
    assert batch["members"] == ["R-14", "R-15", "R-16"] and batch["hours"]["content"] == 3 * 1 + 1


def test_rewording_lets_a_stopped_request_in(ws):
    assert item(plan(ws), "R-08")["status"] == "blocked"
    req(ws, "R-08")["pinned"] = True
    assert item(plan(ws), "R-08")["status"] == "blocked", "forcing must not pass the claims check"
    req(ws, "R-08").update(pinned=False, wording="Berberine 500 mg capsules")
    assert item(plan(ws), "R-08")["status"] == "do"


def test_forcing_shows_its_price_and_letting_go_restores_the_list(ws):
    before = plan(ws)
    req(ws, "R-02")["pinned"] = True
    forced = plan(ws)
    home = item(forced, "R-02")
    assert home["status"] == "do" and "R-06" in [d["id"] for d in home["displaces"]]
    assert home["cost"] == pytest.approx(before["totals"]["month_value"] - forced["totals"]["month_value"])
    req(ws, "R-02")["pinned"] = False
    assert plan(ws) == before


def test_too_much_forced_work_is_refused_and_explained(ws):
    req(ws, "R-02")["pinned"] = req(ws, "R-12")["pinned"] = True
    out = plan(ws)
    assert "46 dev" in out["pin_note"] and item(out, "R-06")["status"] == "do"


def test_a_result_changes_the_next_list(ws):
    before = plan(ws)
    for r in ws["results"]:
        r["counted"] = True
    after = plan(ws)
    assert after["delivery"]["title"] < before["delivery"]["title"]
    assert after["delivery"]["refresh"] > before["delivery"]["refresh"]
    assert (item(before, "R-12")["status"], item(after, "R-12")["status"]) == ("next", "do")


def test_work_on_a_page_a_merge_retires_is_held(ws):
    ws["settings"].update(dev=500, content=500, claims=500, hour_cost=0)
    ws["requests"].append({"id": "R-20", "title": "Polish", "kind": "refresh", "content": 1, "places": 0.1,
                           "pages": ["https://learn.quillfern.example/magnesium-guide"]})
    out = item(plan(ws), "R-20")
    assert out["status"] == "held" and "R-03 retires" in out["reason"]


def test_waiting_for_stopped_work_is_held(ws):
    req(ws, "R-05")["needs"] = ["R-08"]
    out = item(plan(ws), "R-05")
    assert out["status"] == "held" and "R-08" in out["reason"]


def test_no_hours_and_no_requests(ws):
    ws["settings"].update(dev=0, content=0, claims=0)
    assert not [i for i in plan(ws)["items"] if i["status"] == "do"]
    ws["requests"] = []
    assert plan(ws)["items"] == []


def test_forty_requests_stay_quick(ws):
    base = req(ws, "R-17")
    ws["requests"] = [{**base, "id": f"X-{i}", "dev": i % 7, "content": 3 + i % 5,
                       "pages": [r["pages"][0] if r["pages"] else base["pages"][0]]}
                      for i, r in enumerate((ws["requests"] * 3)[:40])]
    start = time.time()
    plan(ws)
    assert time.time() - start < 10


@pytest.mark.parametrize("change,words", [
    (lambda w: w.update(export=""), "empty"),
    (lambda w: w["requests"].append(w["requests"][0]), "same id"),
    (lambda w: req(w, "R-04").update(needs=["R-05"]), "wait for each other"),
    (lambda w: req(w, "R-04").update(needs=["R-99"]), "not on the list"),
    (lambda w: w["settings"].update(dev=-1), "Development hours"),
    (lambda w: req(w, "R-04").update(title="  "), "title"),
])
def test_bad_input_is_explained(ws, change, words):
    change(ws)
    r = client.post("/api/plan", json=ws)
    assert r.status_code == 422 and words in r.json()["detail"]


def test_oversized_body_is_refused():
    assert client.post("/api/plan", content=b"x" * 3_100_000).status_code == 413


def write(ws, i, chat):
    out = plan(ws)
    return ticket.write({"queries": [], "wording": "", **req(ws, i)}, out["facts"][i], item(out, i), chat=chat)


PAGE = "shop.quillfern.example/collections/electrolytes"


def test_ticket_from_rules_has_outcome_and_acceptance(ws):
    t = client.post("/api/ticket", json={"workspace": ws, "id": "R-06"}).json()
    assert t["by"] == "rules" and PAGE in t["do"] and "clicks a month" in t["expect"] and len(t["accept"]) == 4
    assert client.post("/api/ticket", json={"workspace": ws, "id": "R-08"}).status_code == 409
    assert client.post("/api/ticket", json={"workspace": ws, "id": "nope"}).status_code == 404


def test_model_text_is_used_only_when_it_passes(ws):
    good = write(ws, "R-06", lambda *a: (f"Why: The collection lost its traffic.\n\nDo: Check the canonical on {PAGE}.", "m"))
    assert good["by"] == "model"
    for text, why in [("Hello", "two-part"), ("Why: a\n\nDo: b", "name every page"),
                      (f"Why: It lost 77% of clicks.\n\nDo: Fix {PAGE}.", "77"),
                      (f"Why: It broke.\n\nDo: Fix {PAGE} and it will rank.", "ranking"),
                      (f"Why: It cures gout.\n\nDo: Fix {PAGE}.", "health claim")]:
        out = write(ws, "R-06", lambda *a, text=text: (text, "m"))
        assert out["by"] == "rules" and why in out["note"]


def test_model_down_still_gives_a_ticket(ws, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    t = client.post("/api/ticket", json={"workspace": ws, "id": "R-06"})
    assert t.status_code == 200 and t.json()["by"] == "rules" and "did not answer" in t.json()["note"]
    assert client.get("/health").status_code == 200


def test_a_long_site_name_and_a_huge_number_do_not_break_the_list(ws):
    req(ws, "R-17")["pages"] = ["a-very-long-shop-name-for-a-brand-in-many-countries.example/x"]
    assert "No search data" in item(plan(ws), "R-17")["reason"]
    ws["export"] += "\nzinc,shop.quillfern.example/products/zinc,1e308,1e308,2\nzinc a,shop.quillfern.example/products/zinc,1e308,1e308,2"
    assert any("not a number or too large" in n for n in plan(ws)["notes"])


def test_the_guided_path_gives_the_numbers_the_readme_promises(ws):
    first = plan(ws)
    assert req(ws, "R-01")["asked_clicks"] == 9000 and round(first["facts"]["R-01"]["clicks"]) == 394
    req(ws, "R-08")["wording"] = "Berberine 500 mg capsules that support healthy metabolism"
    reworded = plan(ws)["totals"]["month_value"]
    assert round(reworded) - round(first["totals"]["month_value"]) == 969
    assert first["facts"]["R-08"]["claims"]["level"] == "stop" and plan(ws)["facts"]["R-08"]["claims"]["level"] == "review"
    req(ws, "R-02")["pinned"] = True
    home = item(plan(ws), "R-02")
    assert round(home["cost"]) == 5496 and len(home["displaces"]) == 3
    req(ws, "R-02")["pinned"] = False
    titles = plan(ws)["results"][0]
    assert (titles["raw"], titles["brand"]) == (2525, 2475)
    ws["results"][0]["counted"] = ws["results"][2]["counted"] = True
    end = plan(ws)
    assert item(end, "R-12")["status"] == "do" and item(end, "R-05")["status"] == "next"
