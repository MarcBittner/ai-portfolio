import io
import time

import pytest
from fastapi.testclient import TestClient

from polereview import api, intake
from polereview.api import DATA, app

client = TestClient(app)


def keep_review(response):
    """What the page does: the first change of a visitor is answered with the token of their own copy."""
    if "X-Review" in response.headers:
        client.headers["X-Review"] = response.headers["X-Review"]


client.event_hooks["response"].append(keep_review)


@pytest.fixture(autouse=True)
def fresh():
    client.headers.pop("X-Review", None)
    yield
    for token in list(api.store.own):
        api.store.forget(token)


def files(**changes):
    out = {k: {"name": n, "text": (DATA / n).read_text()} for k, n in intake.FILE_NAMES.items()}
    for kind, text in changes.items():
        out[kind]["text"] = text
    return out


def broken(problem):
    return client.get(f"/api/samples/poles?problem={problem}").text


def stopped(body, status=422):
    r = client.post("/api/import", json=body)
    assert r.status_code == status, r.text
    return r.json()["detail"]


def get(path, **headers):
    r = client.get(path, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_lists_and_bars_agree():
    s = get("/api/summary")
    for step in s["steps"]:
        rows = get(f"/api/lists/{step['key']}")
        assert len(rows) == step["poles"] and sum(r["cost"] for r in rows) == pytest.approx(step["dollars"])
    groups = get("/api/open-groups")
    assert sum(g["poles"] for g in groups) == s["still_open"]["poles"] == len(get("/api/lists/still_open"))
    by_key = {x["key"]: x["poles"] for x in s["steps"]}
    assert by_key["planned"] == by_key["replace"] + by_key["measure"] + by_key["proven"] + s["on_paper"]["poles"]


def test_check_speed(capsys):
    start = time.perf_counter()
    r = client.post("/api/run/check").json()
    took = time.perf_counter() - start
    with capsys.disabled():
        print(f"\n{r['poles_checked']} poles checked in {r['seconds']:.3f} s, with visits planned {took:.3f} s")
    assert r["poles_checked"] == 3000 and took < 2


def test_measuring_pole_1187_settles_it():
    top = get("/api/lists/measure")[0]
    assert top["pole_id"] == "1187"
    assert top["visit"]["text"] == \
        "measure the circumference at the ground line. 30.2 inches or more: keep. Less: replace."
    before = get("/api/summary")
    r = client.post("/api/poles/1187/measurements", json={"input": "circ", "value": 30.2}).json()
    assert (r["before"], r["after"], r["measured"]) == ("measure", "keep", True)
    after = get("/api/summary")
    assert after["values"]["proven"]["poles"] == before["values"]["proven"]["poles"] + 1
    assert after["visits"]["visits"] == before["visits"]["visits"] - 1
    assert after["visits"]["open_amount"] == before["visits"]["open_amount"] - top["cost"]
    r = client.post("/api/poles/1187/measurements", json={"input": "circ", "value": 30.1}).json()
    assert r["after"] == "replace"


def test_a_measurement_in_centimetres_is_refused():
    r = client.post("/api/poles/1187/measurements", json={"input": "circ", "value": 78})
    assert r.status_code == 409 and "centimetres" in r.json()["detail"]["message"]
    assert get("/api/lists/measure")[0]["pole_id"] == "1187"


def test_every_visit_text_is_true():
    """Measure the value on the card, and the pole gets the decision on the card."""
    rows = [r for r in get("/api/lists/measure") if r["visit"]["keep_at"] is not None][:40]
    for r in rows:
        v = r["visit"]
        better = 1.001 if v["input"] in ("circ", "shell") else 0.999
        done = client.post(f"/api/poles/{r['pole_id']}/measurements",
                           json={"input": v["input"], "value": v["keep_at"] * better}).json()
        assert done["after"] == "keep", (r["pole_id"], v)


def test_fixing_a_match_moves_the_totals():
    before = get("/api/summary")
    row = next(o for o in get("/api/unmatched")["orders"] if "0734" in o["pole_ref"])
    assert row["how"] == "ambiguous" and "position is at pole 0733" in row["reason"]
    assert client.post("/api/matches", json={"order_id": row["order_id"], "pole_id": "733"}).status_code == 200
    after = get("/api/summary")
    assert after["match"]["not_matched"] == before["match"]["not_matched"] - 1
    assert after["match"]["hand"] == 1
    assert after["values"]["used"]["poles"] == before["values"]["used"]["poles"] + 1
    r = client.post("/api/matches", json={"order_id": row["order_id"], "pole_id": "0412"})
    assert r.status_code == 409 and "already has order" in r.json()["detail"]["message"]
    assert client.post("/api/matches", json={"order_id": "nope", "pole_id": "0412"}).status_code == 404


def test_pole_0412_states_a_wind_speed():
    p = get("/api/poles/0412")
    assert p["ledger"]["still_open"] and p["wind_at_limit"] > p["rule"]["wind_mph"]
    assert sum(x["wind_moment"] + x["steady_moment"] for x in p["loads"]) * p["factor"] == pytest.approx(p["strength"])
    assert client.get("/api/poles/9999").status_code == 404


CHANGES = [("post", "/api/orders/stop", {"district": "River"}), ("post", "/api/orders/late", None),
           ("post", "/api/poles/1187/measurements", {"input": "circ", "value": 30.5}),
           ("post", "/api/matches", {"order_id": "WO-70001", "pole_id": "0733"}),
           ("put", "/api/assumptions", {"discount_rate": 0.09, "circ_loss_pct_year": 1})]


@pytest.mark.parametrize(("method", "path", "body"), CHANGES)
def test_a_change_stays_with_the_visitor_who_made_it(method, path, body):
    before = {p: get(p) for p in ("/api/summary", "/api/unmatched", "/api/lists/measure", "/api/quarters", "/api/poles/1187")}
    assert client.request(method, path, json=body).status_code == 200
    mine = get("/api/summary")
    assert mine["sample"] and (mine["steps"], mine["values"]) != (before["/api/summary"]["steps"], before["/api/summary"]["values"])
    client.headers.pop("X-Review")
    assert {p: get(p) for p in before} == before


def test_two_visitors_can_do_the_same_steps():
    totals = []
    for _ in range(2):
        client.headers.pop("X-Review", None)
        for method, path, body in CHANGES:
            assert client.request(method, path, json=body).status_code == 200
        totals.append(get("/api/summary")["values"])
    assert totals[0] == totals[1] and len(api.store.own) == 2


def test_running_the_stages_leaves_the_sample_alone():
    before = get("/api/summary")
    for stage in ("read", "match", "check"):
        assert client.post(f"/api/run/{stage}").status_code == 200
    after = get("/api/summary")
    assert after | {"timing": 0} == before | {"timing": 0} and "X-Review" not in client.headers


def test_a_refused_change_makes_no_copy():
    assert client.post("/api/poles/1187/measurements", json={"input": "circ", "value": 78}).status_code == 409
    assert client.post("/api/matches", json={"order_id": "nope", "pole_id": "0412"}).status_code == 404
    assert not api.store.own


def test_the_oldest_copy_goes_first_and_its_visitor_is_told():
    first = client.post("/api/orders/stop", json={"district": "River"}).headers["X-Review"]
    for _ in range(api.MAX_COPIES):
        client.headers.pop("X-Review")
        assert client.post("/api/orders/stop", json={"district": "River"}).status_code == 200
    r = client.get("/api/summary", headers={"X-Review": first})
    assert r.status_code == 404 and r.json()["detail"]["kind"] == "expired"
    assert "Your changes" in r.json()["detail"]["message"] and len(api.store.own) == api.MAX_COPIES


def test_own_files_give_the_sample_result_and_stay_private():
    r = client.post("/api/import", json=files())
    assert r.status_code == 201
    token, own = r.json()["review"], r.json()["summary"]
    sample = get("/api/summary")
    assert [s["poles"] for s in own["steps"][:3]] == [s["poles"] for s in sample["steps"][:3]]
    assert own["sample"] is False and own["values"]["agreed"] is None
    mine = {"X-Review": token}
    r = client.post("/api/orders/stop", json={"district": "River"}, headers=mine)
    assert r.status_code == 409 and "own work order system" in r.json()["detail"]["message"]
    late = {"name": "late.csv", "text": (DATA / "work_orders_late.csv").read_text()}
    assert len(client.post("/api/orders/late", json=late, headers=mine).json()["changed"]) == 40
    assert get("/api/summary")["late_loaded"] is False
    book = client.get("/api/review", headers=mine)
    assert book.status_code == 200 and book.content[:2] == b"PK"
    client.delete("/api/import", headers=mine)
    r = client.get("/api/summary", headers=mine)
    assert r.status_code == 404 and r.json()["detail"]["kind"] == "expired"


def test_missing_column_names_it_and_mapping_fixes_it():
    d = stopped(files(poles=broken("missing")))
    assert d["kind"] == "missing_column" and "span_ahead_ft" in d["message"]
    text = (DATA / "poles.csv").read_text().replace("span_ahead_ft", "next span", 1)
    body = files(poles=text)
    assert stopped(body)["rows"][0]["column"] == "span_ahead_ft"
    found = client.post("/api/import/columns", json=body).json()["poles"]
    assert "next span" in found["columns"]
    body["poles"]["columns"] = found["suggested"] | {"span_ahead_ft": "next span"}
    assert client.post("/api/import", json=body).status_code == 201


def test_centimetres_are_named_and_the_offered_fix_works():
    before = get("/api/summary")
    body = files(poles=broken("centimetres"))
    d = stopped(body)
    assert d["kind"] == d["fix"] == "centimetres" and 0 < d["row_count"] <= 60
    assert all(102 <= r["row"] <= 161 for r in d["rows"])
    after = get("/api/summary")
    assert after["steps"] == before["steps"] and after["values"] == before["values"]
    r = client.post("/api/import", json=body | {"centimetres": True})
    assert r.status_code == 201
    assert [s["poles"] for s in r.json()["summary"]["steps"][:3]] == [s["poles"] for s in before["steps"][:3]]


def test_a_failed_import_keeps_the_last_good_own_files():
    token = client.post("/api/import", json=files()).json()["review"]
    r = client.post("/api/import", json=files(poles=broken("missing")), headers={"X-Review": token})
    assert r.status_code == 422
    assert get("/api/summary", **{"X-Review": token})["poles_checked"] == 3000


def test_duplicates_empty_and_unreadable_files():
    d = stopped(files(poles=broken("duplicates")))
    assert d["kind"] == "duplicates" and "0005 (rows 6, 3002)" in d["message"] and d["row_count"] == 4
    assert stopped(files(plan=""))["kind"] == "empty"
    assert stopped(files(orders="order_id,pole_ref,state\n"))["kind"] == "empty"
    d = stopped(files(plan="pole_id,planned_year,cost\n0001,2027,twelve\n"))
    assert d["rows"] == [{"row": 2, "column": "cost", "value": "twelve"}]
    assert stopped(files(plan="pole_id,planned_year,cost\n77777,2027,100\n"))["kind"] == "no_match"


def test_a_20_mb_file_is_refused_by_name():
    d = stopped(files(poles="x" * (20 * 1024 * 1024)), 413)
    assert d["kind"] == "too_large" and "poles.csv is 20.0 MB" in d["message"] and "8 MB" in d["message"]
    r = client.post("/api/import", content=b"x" * (api.MAX_BODY + 1), headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_a_bad_late_export_changes_nothing():
    token = client.post("/api/import", json=files()).json()["review"]
    before = get("/api/summary", **{"X-Review": token})
    r = client.post("/api/orders/late", json={"name": "late.csv", "text": "order_id,pole_ref\n1,2\n"},
                    headers={"X-Review": token})
    assert r.status_code == 422
    assert get("/api/summary", **{"X-Review": token})["values"] == before["values"]


def test_model_factors_are_used_as_given_and_need_no_loads():
    poles = ("pole_id,circuit,lat,lon,grade,safety_factor,result_date\n"
             "1,C1,30,-140,B,2.4,2026-05-01\n2,C1,30.001,-140,B,1.7,2026-05-01\n")
    plan = "pole_id,planned_year,cost\n1,2027,20000\n2,2027,20000\n"
    orders = "order_id,pole_id,status,status_date\nA,1,canceled,2026-05-20\nB,2,open,\n"
    r = client.post("/api/import", json=files(poles=poles, plan=plan, orders=orders))
    assert r.status_code == 201, r.text
    head = {"X-Review": r.json()["review"]}
    rows = {x["pole_id"]: x for x in get("/api/lists/planned", **head)}
    assert rows["1"]["decision"] == "keep" and rows["1"]["source"] == "from your model" and rows["1"]["used"]
    assert rows["2"]["decision"] == "replace"
    assert get("/api/poles/1", **head)["loads"] is None


def test_assumptions_are_checked_and_reset_restores():
    assert client.put("/api/assumptions", json={"discount_rate": 7}).status_code == 422
    assert client.put("/api/assumptions", json={"surprise": 1}).status_code == 422
    before = get("/api/summary")
    client.put("/api/assumptions", json={"circ_loss_pct_year": 1.5})
    assert get("/api/summary")["visits"]["visits"] > before["visits"]["visits"]
    client.delete("/api/import")
    client.headers.pop("X-Review")
    assert get("/api/summary")["values"] == before["values"]


def test_the_page_is_told_the_limits_of_every_number():
    shown = get("/api/assumptions")
    numbers = {k for k, v in shown["values"].items() if isinstance(v, (int, float))}
    assert numbers == shown["limits"].keys()
    assert shown["limits"]["discount_rate"] == [0, 0.5] and shown["limits"]["shell_assumed_min_in"] == [0.1, 10]


def test_no_cache_may_keep_an_answer():
    """A public cache keeps files by their extension and would hand one visitor's workbook to the next."""
    paths = [r.path for r in app.routes if getattr(r, "methods", None) and "GET" in r.methods and r.path.startswith("/api/")]
    assert len(paths) > 10 and not [p for p in paths if "." in p]
    for path in ("/api/review", "/api/crew-cards", "/api/orders-to-stop", "/api/summary", "/api/samples/poles", "/api/lists/nope"):
        assert client.get(path).headers["Cache-Control"] == "private, no-store", path


def test_downloads():
    cards = client.get("/api/crew-cards").text.splitlines()
    assert len(cards) - 1 == get("/api/summary")["visits"]["visits"] and "1187" in cards[1]
    assert api._csv([{"a": "=1+1", "b": -2.5}]) == "a,b\n'=1+1,-2.5\n"
    for kind in intake.FILES:
        table = intake.read(kind, "t", client.get(f"/api/templates/{kind}").text)
        assert len(table.rows) == 3
        assert {c.name for c in intake.FILES[kind]} == intake.suggest(table).keys()
    assert io.BytesIO(client.get("/api/review").content).read(2) == b"PK"
