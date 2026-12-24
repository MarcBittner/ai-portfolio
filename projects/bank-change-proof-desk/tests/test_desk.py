import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connection
from django.test import Client

from proofdesk.models import Case, Desk

pytestmark = pytest.mark.django_db


class Visitor:
    def __init__(self):
        self.http = Client()
        self.load()

    def load(self):
        reply = self.http.get("/api/desk")
        self.desk = reply.json()
        self.cases = {c["payee"].split()[0]: c for c in self.desk["cases"]}
        return self

    def post(self, path, **body):
        return self.http.post(path, json.dumps(body), content_type="application/json")

    def ask(self, name, kind, channel, **more):
        case = self.cases[name]
        reply = self.post(f"/api/cases/{case['id']}/check", version=case["version"], kind=kind, channel=channel, **more)
        if reply.status_code == 200:
            self.cases[name] = reply.json()
        return reply


@pytest.fixture
def me():
    return Visitor()


def test_the_sample_opens_with_each_kind_of_case(me):
    assert {k: c["status"] for k, c in me.cases.items()} == {
        "Harrow": "hold", "Bellmere": "hold", "Corvane": "hold", "Lindqvist": "hold", "Ostrava": "verified"}
    assert "Lindqvist" in me.cases["Corvane"]["reason"]


def test_all_green_checks_fall_with_one_mailbox_and_the_known_number_stops_the_fraud(me):
    harrow = me.cases["Harrow"]
    assert [c["result"] for c in harrow["checks"]] == ["confirmed", "full", "full", "confirmed"]
    seen = me.http.get(f"/api/cases/{harrow['id']}?assume=mail").json()
    assert all(c["fallen"] for c in seen["checks"])
    assert me.ask("Harrow", "confirmation", "contract").json()["status"] == "refused"
    paid = me.post("/api/release", case=harrow["id"], routing="021000021", number="4471902268").json()
    assert paid["release"] is False


def test_a_timeout_is_asked_again_and_the_case_recovers(me):
    assert me.cases["Bellmere"]["checks"][1]["counts"] is None
    assert me.ask("Bellmere", "name", "service").json()["status"] == "hold"
    assert me.ask("Bellmere", "confirmation", "office").json()["status"] == "verified"


def test_changing_the_account_after_the_yes_takes_the_yes_away(me):
    ostrava = me.cases["Ostrava"]
    good = {"case": ostrava["id"], "routing": "", "number": "DE89 3704 0044 0532 0130 00"}
    assert me.post("/api/release", **good).json()["release"] is True
    link = me.post(f"/api/cases/{ostrava['id']}/link", version=ostrava["version"]).json()["link"]
    api = "/api" + link
    thief = {"name": "Jonas Weber", "routing": "021000021", "number": "998877665"}
    assert me.post(api, **thief).status_code == 200
    after = me.load().cases["Ostrava"]
    assert (after["status"], after["account"]) == ("hold", "routing 021000021, account ending 7665")
    assert "another account" in after["checks"][1]["note"]
    assert "before the change" in me.post("/api/release", **good).json()["reason"]
    assert me.post("/api/release", case=ostrava["id"], routing="021000021", number="998877665").json()["release"] is False


def test_the_written_answers_do_not_prove_an_account_a_thief_sends_in(me):
    # The sample's bank and switchboard answered about the first account. They know nothing about another one.
    case = me.cases["Bellmere"]
    link = me.post(f"/api/cases/{case['id']}/link", version=case["version"]).json()["link"]
    assert me.post("/api" + link, name="Priya Nair", routing="021000021", number="998877665").status_code == 200
    assert me.load().cases["Bellmere"]["scripted"] is False
    assert me.ask("Bellmere", "name", "service").status_code == 422
    assert me.ask("Bellmere", "name", "service", answer={"bank_name": "J Doe"}).json()["status"] == "hold"


def test_the_page_can_fill_in_the_account_for_the_last_look(me):
    ostrava, harrow = me.cases["Ostrava"], me.cases["Harrow"]
    assert me.post("/api/release", case=ostrava["id"], **ostrava["pay"]["new"]).json()["release"] is True
    assert ostrava["pay"]["old"] is None
    assert "before the change" in me.post("/api/release", case=harrow["id"], **harrow["pay"]["old"]).json()["reason"]


def test_a_shared_account_is_not_said_to_be_one_check_away(me):
    corvane, lindqvist = me.cases["Corvane"], me.cases["Lindqvist"]
    assert corvane["shared"] and lindqvist["shared"] and not me.cases["Harrow"]["shared"]
    assert "shared account" in lindqvist["next"][0]["why"]


def test_an_unknown_address_offers_the_way_back(me):
    reply = me.http.get("/nowhere")
    assert (reply.status_code, b'href="/"' in reply.content) == (404, True)


OWN = "payee, Bellmere Freight, Inc.\namount, 250,000\naccount, 021000021, 5550012345\nsigner, Ann Field\nchannel, mail, Mail\nchannel, bank, Bank, service\n"


def test_commas_in_names_and_amounts_are_kept(me):
    case = me.post("/api/cases", text=OWN + "check, name, bank, BELLMERE FREIGHT, INC").json()
    assert (case["payee"], case["amount"], case["checks"][0]["result"]) == ("Bellmere Freight, Inc.", 250_000, "full")


@pytest.mark.parametrize(("line", "says"), [
    ("check, confirmation, bank, confirmed, Ann Field", "Line 7: a service cannot confirm"),
    ("channel, sms, Mobile, , 12", "Line 7: say through which channel"),
    ("channel, sms, Mobile, mail, 12, 5", "Line 7: too many"),
    ("amount, 25,00", "Line 7"),
])
def test_a_line_that_would_be_misread_is_refused(me, line, says):
    reply = me.post("/api/cases", text=OWN + line)
    assert reply.status_code == 422
    assert says in reply.json()["error"]


def test_a_link_works_once_and_a_new_one_ends_the_old(me):
    case = me.cases["Bellmere"]
    first = me.post(f"/api/cases/{case['id']}/link", version=case["version"]).json()
    second = me.post(f"/api/cases/{case['id']}/link", version=first["version"]).json()
    form = {"name": "Priya Nair", "routing": "026009593", "number": "1190045527"}
    assert me.post("/api" + first["link"], **form).status_code == 404
    assert me.post("/api" + second["link"], **(form | {"routing": "026009594"})).status_code == 422
    assert me.post("/api" + second["link"], **form).status_code == 200
    assert me.post("/api" + second["link"], **form).status_code == 409


def test_the_payee_page_gives_a_thief_nothing(me):
    case = me.cases["Harrow"]
    link = me.post(f"/api/cases/{case['id']}/link", version=case["version"]).json()["link"]
    assert me.http.get("/api" + link).json() == {"payee": case["payee"]}


def test_acting_on_an_old_view_is_refused(me):
    stale = dict(me.cases["Bellmere"])
    assert me.ask("Bellmere", "name", "service").status_code == 200
    reply = me.post(f"/api/cases/{stale['id']}/check", version=stale["version"], kind="name", channel="service")
    assert reply.status_code == 409


def test_visitors_cannot_reach_each_other(me):
    other = Visitor()
    theirs = other.cases["Ostrava"]["id"]
    assert me.http.get(f"/api/cases/{theirs}").status_code == 404
    assert me.post("/api/release", case=theirs, routing="", number="DE89370400440532013000").status_code == 404
    me.post("/api/reset")
    assert other.load().cases["Ostrava"]["id"] == theirs


def test_the_api_for_payment_systems_needs_the_key(me):
    body = json.dumps({"case": me.cases["Ostrava"]["id"], "number": "DE89370400440532013000"})
    send = lambda key: Client(enforce_csrf_checks=True).post(
        "/api/v1/release", body, content_type="application/json", headers={"Authorization": f"Bearer {key}"})
    assert send(me.desk["api_key"]).json()["release"] is True
    assert send("wrong").status_code == 401


def test_pages_need_the_csrf_token(me):
    strict = Client(enforce_csrf_checks=True)
    strict.get("/api/desk")
    reply = strict.post("/api/reset", "{}", content_type="application/json")
    assert (reply.status_code, "Reload" in reply.json()["error"]) == (403, True)


def test_an_own_case_asks_for_the_answer_and_judges_it(me):
    case = me.post("/api/cases", text=me.desk["own"]).json()
    assert (case["status"], case["takeovers"]) == ("hold", ["mail"])
    me.cases["Own"] = case
    assert me.ask("Own", "confirmation", "desk").status_code == 422
    assert me.ask("Own", "confirmation", "desk", answer={"result": "confirmed", "speaker": "Stranger"}).json()["status"] == "hold"
    assert me.ask("Own", "confirmation", "desk", answer={"result": "confirmed", "speaker": "ann  field"}).json()["status"] == "verified"


@pytest.mark.parametrize(("text", "says"), [
    ("", "no line for a payee"),
    ("hello", "Line 1"),
    ("payee, A\namount, 5\naccount, 021000022, 12345", "Line 3"),
    ("payee, A\namount, -5", "Line 2"),
    ("payee, A\namount, 5\naccount, 021000021, 12345\nsigner, B\nchannel, m, Mail, zz, 3", "not a channel"),
    ("payee, A\namount, 5\naccount, 021000021, 12345\nsigner, B\nchannel, m, Mail\ncheck, name, m, A", "marked as service"),
    ("x" * 21_000, "20,000"),
    ("payee, \0", "cannot be read"),
])
def test_bad_text_names_the_line(me, text, says):
    reply = me.post("/api/cases", text=text)
    assert reply.status_code == 422
    assert says in reply.json()["error"]


def test_rubbish_requests_get_a_sentence(me):
    case = me.cases["Ostrava"]["id"]
    assert me.http.post("/api/release", "nope", content_type="application/json").status_code == 400
    assert me.http.post("/api/release", "[1]", content_type="application/json").status_code == 400
    assert me.post("/api/release", case="1 or 1", routing="", number="x").status_code == 404
    assert me.post("/api/release", case=case, routing=None, number=["x"]).status_code == 422
    assert me.post("/api/release", x="y" * 70_000).status_code == 413
    assert Client().post("/api/reset", "{}", content_type="application/json").status_code == 409


@pytest.mark.django_db(transaction=True)
def test_two_people_acting_at_once_leave_one_answer():
    me = Visitor()
    case = me.cases["Bellmere"]
    cookies = me.http.cookies

    def press(_):
        http = Client()
        http.cookies = cookies
        try:
            return http.post(f"/api/cases/{case['id']}/check", json.dumps({"version": case["version"], "kind": "name", "channel": "service"}),
                             content_type="application/json").status_code
        finally:
            connection.close()

    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(press, range(4)))
    assert codes == [200, 409, 409, 409]
    assert Case.objects.get(id=case["id"]).checks.count() == 3


def test_old_desks_make_room(me, monkeypatch):
    monkeypatch.setattr("proofdesk.desk.MOST_DESKS", 2)
    Visitor()
    Visitor()
    assert Desk.objects.count() == 2
