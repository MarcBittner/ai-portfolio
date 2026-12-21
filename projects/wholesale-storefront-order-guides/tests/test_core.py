import pytest
from fastapi.testclient import TestClient

from storefront import assist, cart, guide, llm, pay, scanner, search
from storefront.api import app


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def top(q, op=None):
    return search.search(q, op)[0]["sku"]


def test_search_survives_typos_and_slang():
    assert top("mozzerella").startswith("DA-MOZ")
    assert "PR-POT-RS" in [h["sku"] for h in search.search("taters")]
    assert top("evoo") == "GR-OIL-EV"
    assert search.search("zzzzqx") == []


def test_guide_item_ranks_first_on_tie():
    assert top("mozzarella cheese", "pizzeria") == "DA-MOZ-LM"


def test_order_guide_suggests_only_the_shortfall():
    g = guide.order_guide("pizzeria")
    rows = {r["sku"]: r for r in g["rows"]}
    assert rows["DA-MOZ-LM"]["suggested_qty"] == 3
    assert rows["GR-TOM-CR"]["suggested_qty"] == 0
    assert guide.order_guide("nobody") is None


def test_volume_discount_and_category_bonus():
    q = cart.price([{"sku": "DA-MOZ-LM", "qty": 5}])
    line = q["lines"][0]
    assert line["gross_cents"] == 5 * 7140
    assert line["discounts"][0]["cents"] == 5 * 7140 * 8 // 100
    assert any("dairy" in d["rule"] for d in q["order_discounts"])
    assert q["fee_cents"] == 0


def test_small_order_fee_and_empty_cart():
    q = cart.price([{"sku": "PK-NAP", "qty": 1}])
    assert q["fee_cents"] == cart.SMALL_ORDER_FEE_CENTS
    assert cart.price([])["total_cents"] == 0
    assert cart.price([{"sku": "nope", "qty": 2}])["lines"] == []


def test_promo_code_only_when_valid():
    base = cart.price([{"sku": "MT-BEF-GR", "qty": 1}])["total_cents"]
    promo = cart.price([{"sku": "MT-BEF-GR", "qty": 1}], "welcome5")["total_cents"]
    assert promo == base - 18900 * 5 // 100
    assert cart.price([{"sku": "MT-BEF-GR", "qty": 1}], "bogus")["total_cents"] == base


def test_checkout_is_idempotent_and_declines_cleanly():
    lines = [{"sku": "MT-BEF-GR", "qty": 1}]
    a = pay.checkout("diner", lines, "", "4242424242424242", "key-idem-1")
    b = pay.checkout("diner", lines, "", "4242424242424242", "key-idem-1")
    assert a["ok"] and b["replayed"] and a["order_id"] == b["order_id"]
    bad = pay.checkout("diner", lines, "", "4000000000000002", "key-decl-1")
    assert not bad["ok"] and "declined" in bad["error"]
    assert not pay.checkout("diner", lines, "", "42", "key-short-1")["ok"]
    assert not pay.checkout("diner", [], "", "4242424242424242", "key-empty-1")["ok"]


def test_scanner():
    assert scanner.scan(" 0070010003\n")["sku"] == "DA-PAR"
    assert not scanner.scan("123")["ok"]


def test_assistant_rules_match_clear_and_flag_ambiguous():
    rows = assist.read_request("4 mozz, 2 tomatos and gloves", "pizzeria", use_model=False)
    by = {r["phrase"]: r for r in rows}
    assert by["gloves"]["sku"] == "PK-GLV-L" and by["gloves"]["qty"] == 1
    assert by["mozz"]["qty"] == 4
    tomato = by["tomatos"]
    assert tomato["status"] == "choose" and tomato["sku"] is None
    assert len(tomato["options"]) >= 2


def test_assistant_model_choice_is_validated(monkeypatch):
    def fake(system, prompt, **kw):
        return llm.Reply("2", "primary", "m", "")

    monkeypatch.setattr(llm, "chat", fake)
    r = assist.read_request("tomatos", "pizzeria")[0]
    assert r["status"] == "matched" and r["sku"] == r["options"][1]["sku"]

    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("9", "primary", "m", ""))
    assert assist.read_request("tomatos", "pizzeria")[0]["status"] == "choose"


def test_assistant_model_unavailable_is_said_plainly():
    r = assist.read_request("tomatos", "pizzeria")[0]
    assert r["status"] == "choose" and "unavailable" in r["how"]


def test_api_round_trip():
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    assert "Wholesale storefront" in c.get("/").text
    assert c.get("/api/guide/nobody").status_code == 404
    assert c.get("/api/search", params={"q": "parm"}).json()[0]["sku"] == "DA-PAR"
    q = c.post("/api/price", json={"lines": [{"sku": "DA-PAR", "qty": 2}]}).json()
    assert q["total_cents"] > 0
    r = c.post("/api/checkout", json={"lines": [{"sku": "DA-PAR", "qty": 2}], "card": "4242424242424242",
                                      "key": "api-key-1"}).json()
    assert r["ok"]
    assert c.post("/api/scan", json={"code": "0070010003"}).json()["ok"]
