import json
import threading
import uuid
from decimal import Decimal as D

import pytest
from django.db import connection
from django.test import Client

from pricefile import sample, store
from pricefile.models import Load, PriceChange, Product, Vendor

ANSWERS = {"cost": "Drop Ship", "carton": {"2": "carton", "6": "each"}, "missing": "stop"}


class Browser:
    def __init__(self) -> None:
        self.id, self.http = str(uuid.uuid4()), Client()

    def get(self, path: str):
        return self.http.get(f"/api/{path}", headers={"X-Workspace": self.id})

    def post(self, path: str, **body):
        return self.http.post(f"/api/{path}", json.dumps(body), "application/json", headers={"X-Workspace": self.id})

    def october(self, **more) -> dict:
        return {"vendor": "fennwick", "file_id": "rugs-october", "email": sample.EMAIL} | more

    def load(self, **more):
        body = self.october(answers=ANSWERS, version=1, key=str(uuid.uuid4())) | more
        return self.post("load", **body)

    def prices(self) -> dict[str, tuple]:
        rows = Product.objects.filter(vendor__workspace_id=self.id, vendor__key="fennwick")
        return {p.sku: (p.cost, p.map, p.price, p.selling) for p in rows}


@pytest.fixture
def browser(db) -> Browser:
    b = Browser()
    assert b.get("desk").status_code == 200
    return b


def test_october_file_opens_with_three_questions(browser):
    d = browser.post("check", **browser.october()).json()
    assert [(q["id"], q["open"]) for q in d["questions"]] == [("cost", True), ("carton", True), ("missing", True)]
    assert not d["ready"] and d["email"]["ended"] == ["Marlow", "Tessel"]


def test_load_refuses_while_a_question_is_open(browser):
    before = browser.prices()
    r = browser.load(answers={"cost": "Drop Ship"})
    assert r.status_code == 409 and "still open" in r.json()["detail"]
    assert browser.prices() == before and not Load.objects.exists()


def test_load_writes_safe_rows_and_leaves_held_ones(browser):
    before = browser.prices()
    d = browser.post("check", **browser.october(answers=ANSWERS)).json()
    done = browser.load().json()
    after = browser.prices()
    changed = {s for s in after if after[s] != before[s]}
    assert len(changed) == d["summary"]["writes"] == done["costs"] + done["stopped"]
    held = {r["sku"] for r in d["rows"] if r["state"] == "hold"}
    assert held and not held & changed
    # KEL-1505: 9' x 12' at 4% more. Its row on the page and in the store must be the same.
    row = next(r for r in d["rows"] if r["sku"] == "KEL-1505")
    assert after["KEL-1505"][0] == D(row["cost"]) and after["KEL-1505"][2] == D(row["price"])


def test_undo_restores_every_product_and_what_was_learned(browser):
    before = browser.prices()
    done = browser.load().json()
    vendor = Vendor.objects.get(workspace_id=browser.id, key="fennwick")
    assert (vendor.saved_cost, vendor.saved_basis) == ("Drop Ship", {"2": "carton", "6": "each"})
    assert browser.post("undo", vendor="fennwick", load=done["id"]).status_code == 200
    vendor.refresh_from_db()
    assert browser.prices() == before
    assert (vendor.saved_cost, vendor.saved_basis) == ("Dealer Cost", {"2": "each", "6": "each"})
    assert browser.post("undo", vendor="fennwick", load=done["id"]).status_code == 409


def test_answers_carry_to_november(browser):
    november = {"vendor": "fennwick", "file_id": "rugs-november"}
    assert not browser.post("check", **november).json()["ready"]
    browser.load()
    d = browser.post("check", **november).json()
    assert d["ready"] and [q["by"] for q in d["questions"]] == ["last file", "last file"]
    assert browser.load(file_id="rugs-november", answers={}, email="", version=2).status_code == 200


def test_the_desk_names_every_load_that_stands(browser):
    """The page warns before an older file is loaded over a newer one."""
    def loaded():
        return next(v["loaded"] for v in browser.get("desk").json()["vendors"] if v["key"] == "fennwick")

    browser.load()
    november = browser.load(file_id="rugs-november", answers={}, email="", version=2).json()
    assert loaded() == ["Fennwick price list OCT.csv", "Fennwick price list NOV.csv"]
    browser.post("undo", vendor="fennwick", load=november["id"])
    assert loaded() == ["Fennwick price list OCT.csv"]


def test_same_button_twice_loads_once(browser):
    key = str(uuid.uuid4())
    first, second = browser.load(key=key), browser.load(key=key)
    assert first.json()["id"] == second.json()["id"] and Load.objects.count() == 1


def test_old_page_cannot_load_over_a_newer_one(browser):
    browser.load()
    after = browser.prices()
    r = browser.load(answers=ANSWERS | {"cost": "Stocking Dealer"})
    assert r.status_code == 409 and "changed after you opened" in r.json()["detail"]
    assert browser.prices() == after


def test_a_failure_half_way_leaves_nothing_behind(browser, monkeypatch):
    before = browser.prices()

    def fail(*a, **k):
        raise RuntimeError("the disk is full")

    monkeypatch.setattr(Vendor, "save", fail)
    browser.http.raise_request_exception = False
    assert browser.load().status_code == 500
    assert browser.prices() == before and not Load.objects.exists() and not PriceChange.objects.exists()


def test_visitors_do_not_see_each_other(browser):
    other = Browser()
    other.get("desk")
    before = other.prices()
    browser.load()
    assert other.prices() == before
    browser.post("reset")
    assert browser.prices() == before


def test_unknown_browser_after_a_restart_gets_a_fresh_store(db):
    d = Browser().post("check", vendor="fennwick", file_id="rugs-october")
    assert d.status_code == 200 and d.json()["version"] == 1


@pytest.mark.django_db(transaction=True)
def test_two_tabs_loading_at_once():
    b = Browser()
    b.get("desk")
    codes, gate = [], threading.Barrier(2)

    def go(column: str) -> None:
        body = b.october(answers=ANSWERS | {"cost": column}, version=1, key=str(uuid.uuid4()))
        gate.wait()
        codes.append(Client().post("/api/load", json.dumps(body), "application/json",
                                   headers={"X-Workspace": b.id}).status_code)
        connection.close()

    tabs = [threading.Thread(target=go, args=(c,)) for c in ("Drop Ship", "Stocking Dealer")]
    [t.start() for t in tabs]
    [t.join() for t in tabs]
    assert sorted(codes) == [200, 409] and Load.objects.count() == 1


@pytest.mark.django_db(transaction=True)
def test_two_tabs_opening_at_once_make_one_store():
    b, codes = Browser(), []

    def go() -> None:
        codes.append(Client().get("/api/desk", headers={"X-Workspace": b.id}).status_code)
        connection.close()

    tabs = [threading.Thread(target=go) for _ in range(6)]
    [t.start() for t in tabs]
    [t.join() for t in tabs]
    assert codes == [200] * 6 and Vendor.objects.filter(workspace_id=b.id).count() == 2


def test_oldest_stores_are_dropped(db, monkeypatch):
    monkeypatch.setattr(store, "MAX_WORKSPACES", 2)
    ids = [uuid.uuid4() for _ in range(3)]
    for i in ids:
        store.ensure(i)
    assert set(Vendor.objects.values_list("workspace_id", flat=True)) == set(ids[1:])
