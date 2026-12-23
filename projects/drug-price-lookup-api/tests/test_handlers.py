import json

import psycopg
import pytest

from drugref import db, handlers

ARVELIX, DOSTREL, NEROVAN = "90001-0101-01", "90005-0501-60", "90003-0301-30"


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    db.load()


def call(handler, role="analyst", path=None, query=None, body=None):
    claims = {"role": role} if role else {}
    out = handler({"requestContext": {"requestId": "t", "authorizer": {"jwt": {"claims": claims}}},
                   "pathParameters": path or {}, "queryStringParameters": query or {},
                   "body": json.dumps(body) if isinstance(body, dict) else body, "headers": {}}, None)
    return out["statusCode"], json.loads(out["body"])


def price(ndc, as_of, role="analyst"):
    return call(handlers.drug_price, role, {"ndc": ndc}, {"as_of": as_of})


@pytest.mark.parametrize("as_of,amount,source", [
    ("2026-06-30", "3220.00", "list-price-2026-01.csv"),
    ("2026-07-01", "3380.00", "list-price-2026-07.csv"),
    ("2027-01-01", "3495.00", "list-price-2027-01.csv"),
])
def test_price_is_the_one_in_effect_on_the_date(as_of, amount, source):
    status, body = price(ARVELIX, as_of)
    assert status == 200
    assert (body["list_price"]["unit_price"], body["list_price"]["source_file"]) == (amount, source)


def test_missing_data_is_reported_as_missing_not_zero():
    status, body = price(DOSTREL, "2026-12-15")
    assert status == 200 and body["list_price"] is None and body["plan_net_price"] is None
    assert price("00000-0000-00", "2026-12-15")[0] == 404
    assert price(ARVELIX, "2025-01-01")[1]["list_price"] is None


def test_error_responses():
    assert price(ARVELIX, "next week")[0] == 400
    assert call(handlers.ask, body="not json")[0] == 400
    assert call(handlers.ask, body={"question": " "})[0] == 400


def test_server_fault_gives_a_request_id_and_no_detail(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://nobody@127.0.0.1:1/none?connect_timeout=3")
    status, body = price(ARVELIX, "2026-12-15")
    assert status == 500 and body == {"error": "Something failed on our side", "request_id": "t"}


@pytest.mark.parametrize("role,status", [(None, 401), ("intern", 401), ("member_services", 403), ("analyst", 200)])
def test_price_files_are_for_analysts_only(role, status):
    assert call(handlers.price_files, role)[0] == status


def test_member_services_never_receives_the_net_price():
    status, body = price(ARVELIX, "2026-12-15", "member_services")
    assert status == 200 and set(body) == set(handlers.APPROVED_FIELDS["member_services"])
    assert "2105.40" not in json.dumps(body)


def test_database_itself_refuses_the_net_view_and_any_write():
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.read("member_services", "SELECT * FROM approved.net_prices")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.read("analyst", "SELECT * FROM ref.prices")
    with pytest.raises((psycopg.errors.InsufficientPrivilege, psycopg.errors.ReadOnlySqlTransaction)):
        db.read("analyst", "DELETE FROM approved.drugs RETURNING ndc")


def test_search_text_is_data_not_sql():
    assert call(handlers.list_drugs, query={"q": "' OR 1=1 --"})[1] == {"drugs": []}
    assert call(handlers.list_drugs, query={"q": "%"})[1] == {"drugs": []}
    assert [d["brand"] for d in call(handlers.list_drugs, query={"q": "arve"})[1]["drugs"]] == ["Arvelix"]


def test_loaded_prices_match_the_control_figures():
    files = {f["name"]: f for f in call(handlers.price_files)[1]["files"]}
    assert {n: f["rows_loaded"] for n, f in files.items()} == {
        "list-price-2026-01.csv": 4, "list-price-2026-07.csv": 2,
        "plan-net-2026-07.csv": 3, "list-price-2027-01.csv": 2}
    assert [r["reason"] for r in files["list-price-2026-07.csv"]["rejected"]] == [
        "Price must be above zero", "NDC is not in the drug reference", "Effective date is not YYYY-MM-DD"]
    assert "expected 4 rows, got 3" in files["plan-net-2026-07.csv"]["status"]
    assert price(NEROVAN, "2027-01-01")[1]["list_price"]["unit_price"] == "441.00"
