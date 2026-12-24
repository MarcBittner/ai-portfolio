import re

import httpx
import pytest
from fastapi.testclient import TestClient

from itplanner import main, note, sample
from itplanner.solve import solve, ways
from itplanner.table import TableError, read_items

RECORDS = "AI summary of medical records"


@pytest.fixture
def client(monkeypatch):
    for name in ("LLM_GATEWAY_URL", "LLM_MODEL", "LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(main, "cap", note.DayCap(100))
    return TestClient(main.app)


@pytest.fixture
def inputs(client):
    return client.get("/api/sample").json()["inputs"]


def kinds(plan):
    return {c["title"]: c["kind"] for c in plan["choices"]}


def test_the_guided_path(client, inputs):
    first = client.post("/api/plan", json=inputs).json()
    assert first["fits"] and first["proven_best"]
    assert kinds(first)[RECORDS] == "build"
    assert kinds(first)["Shared reports for every department"] == "wait"

    next(i for i in inputs["items"] if i["id"] == RECORDS)["agreement"] = 2
    signed = client.post("/api/plan", json=inputs).json()
    assert kinds(signed)[RECORDS] == "buy"
    assert kinds(signed)["Shared reports for every department"] == "build"
    assert signed["value"] > first["value"]

    next(p for p in inputs["people"] if p["skill"] == "security")["leaves_after"] = 1
    gone = client.post("/api/plan", json=inputs).json()
    assert not gone["fits"]
    assert {s["skill"] for s in gone["shortages"]} == {"security"}

    inputs["contractor"] = True
    covered = client.post("/api/plan", json=inputs).json()
    assert covered["fits"] and 0 < covered["contractor_cost"] and covered["value"] < signed["value"]
    assert covered["spend"] <= inputs["budget"]


def test_every_plan_stays_inside_hours_money_and_dates(client, inputs):
    for hires in (0, 6, 12, 14):
        inputs["hires"] = hires
        plan = client.post("/api/plan", json=inputs).json()
        assert plan["fits"]
        assert all(m["used"] <= m["room"] + m["contractor"] + 0.11 for m in plan["months"])
        assert plan["spend"] <= inputs["budget"]
        assert all(c["live"] <= c["due"] for c in plan["choices"] if c["due"])


def test_forcing_the_portal_costs_something(client, inputs):
    ways = client.post("/api/compare", json={"inputs": inputs, "item": "Client portal"}).json()
    build = next(w for w in ways if w["kind"] == "build")
    assert build["difference"] < 0 and build["changes"]
    assert client.post("/api/compare", json={"inputs": inputs, "item": "nope"}).status_code == 422


def test_wrong_input_gets_a_sentence(client, inputs):
    reply = client.post("/api/plan", json={**inputs, "hires": -1})
    assert reply.status_code == 422 and reply.json()["reason"].startswith("hires:")
    reply = client.post("/api/plan", json={**inputs, "items": []})
    assert reply.status_code == 422 and "items" in reply.json()["reason"]


@pytest.mark.parametrize(("text", "says"), [
    ("", "empty"),
    ("a,b\n1,2", "Missing: request, option"),
    ("request,option\n", "no request"),
    ("request,option,colour\nX,buy,red", "Unknown column “colour”"),
    ("request,option,data\nX,buy,lots", "Row 2: “lots” in “data” is not a number"),
    ("request,option\nX,rent", "Row 2: the option must be"),
    ("request,option\nX,today", "no option to build, buy or stop"),
    ("request,option,due month\nX,buy,99", "due"),
    ("request,option,work months\nX,buy,1.5", "whole number"),
    ("request,option\nX,buy,3", "Row 2 has 3 cells"),
    ('request,option\n"X,buy', "cannot be read"),
    ("request,option,data\nX,buy,-5", "effort data"),
])
def test_a_wrong_table_names_the_row(text, says):
    with pytest.raises(TableError, match=".*") as error:
        read_items(text)
    assert says in str(error.value)


def test_a_table_from_a_spreadsheet():
    items = read_items("\ufeffRequest;Option;Once;Data\nReports;buy;$1,200;40\n\nReports;build;;200\n")
    assert [(o.kind, o.once, o.effort["data"]) for o in items[0].options] == [("buy", 1200, 40), ("build", 0, 200)]
    assert read_items(sample.CSV) == sample.inputs().items


def gateway(monkeypatch, answer):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    real = httpx.AsyncClient
    monkeypatch.setattr(note.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(answer), **kw))


def test_the_note_without_a_model_names_every_decision(client, inputs):
    made = client.post("/api/note", json=inputs).json()
    assert "No language model" in made["by"]
    for title, kind in kinds(client.post("/api/plan", json=inputs).json()).items():
        assert title in made["text"] or kind == "keep"


def test_the_note_of_a_model_is_checked(client, inputs, monkeypatch):
    rules = client.post("/api/note", json=inputs).json()["text"]
    reply = {"text": rules.replace("We buy", "We will buy")}
    gateway(monkeypatch, lambda r: httpx.Response(200, json={"model": "m-1", "choices": [{"message": {"content": reply["text"]}}]}))
    good = client.post("/api/note", json=inputs).json()
    assert good["by"].startswith("Reworded by m-1") and "We will buy" in good["text"]
    reply["text"] = rules + " This saves 9,999 hours."
    made = client.post("/api/note", json=inputs).json()
    assert "9999" in made["by"] and made["text"] == rules
    reply["text"] = rules.replace("Client portal", "the portal")
    assert "Client portal" in client.post("/api/note", json=inputs).json()["by"]
    next(p for p in inputs["people"] if p["skill"] == "security")["leaves_after"] = 0
    rules = note.by_rules(client.post("/api/plan", json=inputs).json(), 150000)
    reply["text"] = rules.replace("cannot keep", "keeps").replace("Short:", "Needed:")
    assert "fixed dates" in client.post("/api/note", json=inputs).json()["by"]


@pytest.mark.parametrize(("change", "says"), [
    (lambda t: t.replace("We build:", "We stop:"), "did not say clearly"),
    (lambda t: t.replace("Not now: Client portal.", "We build: Client portal."), "Client portal"),
    (lambda t: t.replace("AI notes from client calls (month 2)", "AI notes from client calls (month 3)"), "month of “AI notes"),
    (lambda t: t + "\nWe stop Client portal.", "Client portal"),
])
def test_a_model_note_that_swaps_a_decision_or_a_month_is_thrown_away(client, inputs, change, says):
    plan = client.post("/api/plan", json=inputs).json()
    rules = note.by_rules(plan, 150000)
    assert note.fault(rules, rules, plan) == ""
    assert change(rules) != rules
    assert says in note.fault(change(rules), rules, plan)


def test_a_model_note_in_free_sentences_passes(client, inputs):
    plan = client.post("/api/plan", json=inputs).json()
    rules = note.by_rules(plan, 150000)
    names = {k: [f"{c['title']} from month {c['live']}" if c["live"] else c["title"] for c in plan["choices"] if c["kind"] == k] for k in ("build", "buy", "stop", "wait")}
    text = " ".join(f"{verb} {' and '.join(names[k])}." for k, verb in
                    (("build", "Our team builds"), ("buy", "We are buying"), ("stop", "We will stop"), ("wait", "Two things have to wait:")))
    assert note.fault(text, rules, plan) == ""


@pytest.mark.parametrize("answer", [httpx.Response(500), httpx.Response(200, text="x"), httpx.Response(200, json={"choices": []})])
def test_a_broken_model_leaves_the_rules(client, inputs, monkeypatch, answer):
    gateway(monkeypatch, lambda r: answer)
    made = client.post("/api/note", json=inputs)
    assert made.status_code == 200 and "did not answer" in made.json()["by"]


def test_a_dead_address(client, inputs, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "did not answer" in client.post("/api/note", json=inputs).json()["by"]


def test_every_request_of_the_sample_can_be_opened_while_the_dates_do_not_fit(client, inputs):
    next(p for p in inputs["people"] if p["skill"] == "security")["leaves_after"] = 1
    for i in inputs["items"]:
        reply = client.post("/api/compare", json={"inputs": inputs, "item": i["id"]})
        assert reply.status_code == 200, (i["id"], reply.text)


def test_the_portal_reason_after_the_guided_path_is_true(client, inputs):
    """5 security hours are missing even with the contractor, so money alone would not help."""
    next(i for i in inputs["items"] if i["id"] == RECORDS)["agreement"] = 2
    next(p for p in inputs["people"] if p["skill"] == "security")["leaves_after"] = 1
    inputs["contractor"] = True
    plan = client.post("/api/plan", json=inputs).json()
    portal = next(c for c in plan["choices"] if c["id"] == "Client portal")
    assert "5 security hours short" in portal["reason"] and "even with a contractor" in portal["reason"]


@pytest.mark.parametrize(("text", "says"), [
    ("request,option,needs\nX,buy,ghost", "“X” needs “ghost”, which is not in the list"),
    ("request,option,needs\nX,buy,Y\nY,buy,X", "waits for itself"),
    ("request,option\nX,buy\nX,buy", "two options to buy"),
    ("request,option\n" + "".join(f"R{n},buy\n" for n in range(41)), "41 requests"),
])
def test_a_table_the_planner_could_not_use_is_refused_before_it_replaces_the_list(client, text, says):
    reply = client.post("/api/table", json={"csv": text})
    assert reply.status_code == 422 and says in reply.json()["reason"]


@pytest.mark.parametrize("signed", [False, True])
def test_the_sum_a_reason_names_is_enough(signed):
    """With that much more money, and each other decision as it is, the request fits."""
    inputs = sample.inputs()
    if signed:
        next(i for i in inputs.items if i.id == RECORDS).agreement = 2
        inputs.hires = 24
    next(p for p in inputs.people if p.skill == "security").leaves_after = 1
    inputs.contractor = True
    plan = solve(inputs)
    over = {c["id"]: int(re.search(r"\$([\d,]+) over the budget", c["reason"])[1].replace(",", ""))
            for c in plan["choices"] if "over the budget" in c["reason"]}
    assert over
    kept = {i.id: [w for w in ways(inputs, i) if (w and (w[0].kind, w[1])) == (c["start"] and (c["kind"], c["start"]))]
            for i, c in zip(inputs.items, plan["choices"], strict=True)}
    assert all(len(w) == 1 for w in kept.values())
    for id, dollars in over.items():
        item = next(i for i in inputs.items if i.id == id)
        richer = inputs.model_copy(update={"budget": inputs.budget + dollars + 1})
        assert solve(richer, {**kept, id: [w for w in ways(inputs, item) if w]})["fits"]
        poorer = inputs.model_copy(update={"budget": inputs.budget + dollars - 5})
        # With less there is either no room, or only a way that loses money.
        less = solve(poorer, {**kept, id: [w for w in ways(inputs, item) if w]})
        assert not less["fits"] or less["value"] <= plan["value"]


def test_too_long_gets_a_sentence(client):
    reply = client.post("/api/table", json={"csv": "x" * 300_000})
    assert reply.status_code == 422 and reply.json()["reason"] == "The table is too long. The limit is 200,000 characters."
    reply = client.post("/api/table", json={"csv": "request,option\n" + "A" * 81 + ",buy"})
    assert "longer than 80 characters" in reply.json()["reason"] and " id" not in reply.json()["reason"]
    reply = client.post("/api/table", content=b"x" * 3_000_000)
    assert reply.status_code == 413 and "too large" in reply.json()["reason"]


def test_a_tiny_shortage_is_not_called_zero(client, inputs):
    next(p for p in inputs["people"] if p["name"] == "Systems 1")["leaves_after"] = 0
    plan = client.post("/api/plan", json=inputs).json()
    assert any(s["hours"] < 0.5 for s in plan["shortages"])
    assert " 0 " not in client.post("/api/note", json=inputs).json()["text"].split("New requests")[0]
