import httpx
import pytest
from fastapi.testclient import TestClient

from biddesk import page
from biddesk.main import app

client = TestClient(app)
FILES = {s["id"]: s["file"] for s in client.get("/api/samples").json()}
SAFE = {"people": {"data": 2}, "known": {"sources": 1}}


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def post(path, status=200, file=FILES["claims"], **body):
    r = client.post(path, json={"file": file} | body)
    assert r.status_code == status, r.text
    return r.json()


def test_the_guided_path_on_the_sample():
    a = post("/api/desk")
    assert a["advice"]["verdict"] == "discovery" and a["holds"] == pytest.approx(.414, abs=.001)
    second = next(x for x in a["levers"] if (x["kind"], x["target"]) == ("add", "data"))
    assert second["cost"] < 0 and second["weeks"] < 0, "one more person makes the project cheaper: less paid waiting"
    b = post("/api/desk", plan={"people": {"data": 2}})
    assert b["holds"] == pytest.approx(second["holds"])
    c = post("/api/desk", plan=SAFE)
    assert c["advice"]["verdict"] == "limits"
    assert c["advice"]["limits"] == [{"fact": "access", "allowed": [0, 1]}]


def test_the_outside_service_is_ruled_out_when_data_must_stay():
    d = post("/api/desk", plan={"design": "outside", "known": {"residency": 1}})
    assert d["possible"] == 0 and d["holds"] == 0 and d["advice"]["verdict"] == "decline"


def test_dots_carry_all_the_chance_and_any_case_can_be_opened():
    d = post("/api/desk")
    assert sum(x["chance"] for x in d["dots"]) == pytest.approx(1)
    dot = d["dots"][-1]
    c = post("/api/desk", case=dot["answers"])["case"]
    assert c["answers"] == dot["answers"] and round(c["cost"]) == dot["cost"] and c["ok"] == dot["ok"]


@pytest.mark.parametrize("name", FILES)
@pytest.mark.parametrize("lang", ["en", "fr"])
@pytest.mark.parametrize("plan", [{}, SAFE, {"price": 2_000_000, "deadline_weeks": 60}])
def test_the_rule_written_page_passes_its_own_checks(name, lang, plan):
    if name == "forecast" and plan is SAFE:
        plan = {"cut": ["waste"], "known": {"tills": 0}, "deadline_weeks": 30}
    p = post("/api/page", file=FILES[name], lang=lang, plan=plan)
    assert p["source"] == "rule" and all(c["ok"] for c in p["checks"]), p


def verdicts(text, lang="en", plan=None):
    return {c["code"]: c["ok"] for c in post("/api/page/check", text=text, lang=lang, plan=SAFE if plan is None else plan)["checks"]}


def test_the_page_check_catches_each_fault():
    good = post("/api/page", plan=SAFE)["text"]
    assert "$390,000" in good and "Read access: 1 week or 3 weeks" in good and "Source systems: 4 to 7" in good
    assert all(verdicts(good).values())
    assert not verdicts(good + " It saves 40 jobs.")["numbers"]
    assert not verdicts(good.replace("3 weeks", "a while"))["terms"]
    assert not verdicts(good.replace("$390,000", "a fair price"))["terms"]
    assert not verdicts(good + " Our margin is thin.")["internal"]
    assert not verdicts(good + " We guarantee it.")["promise"]
    assert not verdicts(good, lang="fr")["language"]
    assert not verdicts("")["length"]


def test_a_discovery_page_may_not_carry_a_price():
    good = post("/api/page")["text"]
    assert all(verdicts(good, plan={}).values())
    assert not verdicts(good + " About $7.", plan={})["numbers"]


def test_french_money_is_read_as_one_number():
    good = post("/api/page", lang="fr", plan=SAFE)["text"]
    assert "390 000 $" in good
    assert verdicts(good.replace("390 000", "390\u202f000"), lang="fr")["terms"]
    assert not verdicts(good.replace("390 000", "390 500"), lang="fr")["numbers"]


def test_no_page_for_a_bid_that_cannot_hold():
    assert "no page to send" in post("/api/page", 422, plan={"price": 1000})["problems"][0]


def test_a_model_page_is_used_only_when_it_passes():
    f = {"language": "English", "project": "P", "need": "N", "design": "D", "work": [], "left_out": [],
         "price": "$5,000", "weeks": "3", "limits": []}
    good = "We deliver this to you in 3 weeks for $5,000 and we measure the quality on your data before you go live with it."
    assert page.write(f, "en", ask=lambda _: good)["source"] == "model"
    bad = page.write(f, "en", ask=lambda _: good + " Our margin is 25%.")
    assert bad["source"] == "rule" and {c["code"] for c in bad["refused"]["checks"]} == {"numbers", "internal"}


@pytest.mark.parametrize("answer", [
    lambda *a, **k: (_ for _ in ()).throw(httpx.ReadTimeout("slow")),
    lambda *a, **k: httpx.Response(500, request=httpx.Request("POST", "http://x")),
    lambda *a, **k: httpx.Response(200, text="<html>", request=httpx.Request("POST", "http://x")),
    lambda *a, **k: httpx.Response(200, json=[], request=httpx.Request("POST", "http://x")),
])
def test_a_dead_model_gives_the_rule_page_and_says_so(monkeypatch, answer):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(httpx, "post", answer)
    p = post("/api/page", plan=SAFE)
    assert (p["source"], p["why"]) == ("rule", "no_answer")


@pytest.mark.parametrize("plan, says", [
    ({"design": "x"}, "No design called x"), ({"people": {"data": 0}}, "use 1 to 9 people"),
    ({"cut": ["load"]}, "is not optional"), ({"known": {"sources": 7}}, "No answer 7"),
    ({"chances": {"sources": [0, 0, 0]}}, "above 0"), ({"price": -1}, "price"), ({"deadline_weeks": 0}, "deadline weeks"),
])
def test_a_wrong_plan_is_answered_in_words(plan, says):
    assert any(says in p for p in post("/api/desk", 422, plan=plan)["problems"])


def test_a_body_too_large_is_refused_before_it_is_read():
    # 150 MB in one request used to end the container, for every visitor.
    r = client.post("/api/desk", content=b"a" * 700_000)
    assert r.status_code == 413 and r.json()["problems"] and r.headers["cache-control"] == "no-store"
    # Sent in pieces, without a length up front.
    assert client.post("/api/desk", content=(b"a" * 100_000 for _ in range(7))).status_code == 413
    # The longest bid the desk takes still gets in, also when each sign needs six bytes.
    assert "problems" in post("/api/desk", 422, file="\u00e9" * 60_000)


@pytest.mark.parametrize("file", ["", "[]", "a: [", "title: 2026-13-45", "- - - -", "\x00", "a: &x 1", "? [a]\n: b", "[" * 5000])
def test_a_broken_file_is_answered_in_words(file):
    assert post("/api/desk", 422, file=file)["problems"]
