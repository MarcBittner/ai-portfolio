import httpx
import pytest
from fastapi.testclient import TestClient

from rolloutdesk import desk, notes
from rolloutdesk.main import Settings, app

client = TestClient(app)
HEAD = "lot,wafer,set_up,bad,notebook_score,product_score,today_alarm\n"


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def own(csv, **kw):
    return client.post("/api/own-scores", json={"csv": csv, "limit": 10, **kw})


def test_health():
    assert client.get("/health").status_code == 200


def test_two_visitors_do_not_see_each_others_work():
    a = client.post("/api/board", json={"work": ["window"]}).json()
    b = client.post("/api/board", json={}).json()
    assert a["fabs"][2]["after"]["decision"] == "on" and b["fabs"][2]["after"]["decision"] == "hold"


@pytest.mark.parametrize("body", [
    {"work": ["own:nowhere"]}, {"work": ["upgrade:alder"]}, {"eng": -1}, {"ds": "many"}, {"eng": 1e9},
    {"promised": ["moon"]}, {"max_false": {"dun": 101}}, {"costs": {"own": [1]}}, {"extra": 1}, []])
def test_wrong_settings_get_one_plain_sentence(body):
    r = client.post("/api/board", json=body)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_not_a_number_is_refused():
    r = client.post("/api/board", content='{"eng": NaN}', headers={"content-type": "application/json"})
    assert r.status_code == 422


def test_unknown_fab():
    assert client.post("/api/fabs/moon", json={}).status_code == 422


def test_a_large_body_is_refused():
    assert own("x" * 700_000).status_code == 413


def test_the_example_table_gets_the_same_verdict_as_the_board():
    e = client.get("/api/example").json()
    got = own(e["csv"], limit=e["limit"]).json()
    corran = client.post("/api/board", json={}).json()["fabs"][2]["now"]
    assert got["decision"] == corran["decision"] == "hold"
    assert [c["text"] for c in got["checks"]] == [c["text"] for c in corran["checks"]][:4]
    assert got["skipped"] == 78


def test_a_table_of_ones_own():
    rows = [f"G{i},1,no,no,1,1,no" for i in range(50)] + [f"B{i},1,no,yes,30,30,yes" for i in range(14)]
    assert own(HEAD + "\n".join(rows)).json()["label"] == "Alarms on"
    got = own(HEAD + "\n".join(rows + ["X,1,no,yes,30,2,yes"])).json()
    assert got["label"] == "Hold" and got["look"][0]["lot"] == "X"


@pytest.mark.parametrize("csv, says", [
    ("", "empty"), ("lot,wafer\n1,2", "Missing: set_up"), (HEAD, "no wafers"),
    (HEAD + "A,1,no,maybe,1,1,no", "Line 2: bad must be yes or no"),
    (HEAD + "A,1,no,no,high,1,no", "Line 2: notebook_score must be a number"),
    (HEAD + "A,1,no,no,nan,1,no", "must be a number"), (HEAD + "A,1,no,no,1,1", "Line 2 has 6 values"),
    (HEAD + "A,1,no,no,1,1,no\nA,1,no,no,1,1,no", "listed twice"),
    (HEAD + "A,1,yes,no,1,1,no\nA,2,no,no,1,1,no", "both set-up and judged"),
    (HEAD + '"A,1,no,no,1,1,no', ""), (HEAD + "\n".join(f"A{i},1,no,no,1,1,no" for i in range(5001)), "5000")])
def test_a_broken_table_is_explained(csv, says):
    r = own(csv)
    assert r.status_code == 422 and says in r.json()["detail"]


def test_tables_from_a_spreadsheet_use_tabs_or_semicolons():
    for mark in "\t;":
        assert own((HEAD + "A,1,no,no,1,1,no").replace(",", mark)).status_code == 200


def note(fab="east", **settings):
    return client.post(f"/api/fabs/{fab}/note", json=settings).json()


def test_note_without_a_model():
    got = note()
    assert got["by"] == "rules" and "No language model is connected" in got["line"]
    assert "Eastholm: Silent run." in got["text"] and "Today's limits stay on" in got["text"]


def answer(monkeypatch, text, status=200):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway")
    monkeypatch.setattr(httpx, "post", lambda url, **kw: httpx.Response(
        status, json={"choices": [{"message": {"content": text}}]}, request=httpx.Request("POST", url)))


GOOD = "Eastholm is a silent run for now. Today's limits stay on. The model would miss 2 of the 20 wafers they catch."


def test_a_true_draft_is_shown(monkeypatch):
    answer(monkeypatch, GOOD)
    assert note()["by"] == "model"


@pytest.mark.parametrize("text, why", [
    (GOOD.replace("20", "25"), "not in the facts: 25"), (GOOD.replace("miss 2", "miss three"), "not in the facts: 3"),
    (GOOD.replace("Eastholm", "The fab"), "does not name the fab"),
    (GOOD.replace("silent run", "pause"), "does not say"), (GOOD + " Next week: alarms on.", "also says"),
    (GOOD.replace("Today's limits stay on.", ""), "today's limits"), (GOOD + " Like Dunmere.", "another fab"),
    (GOOD + " It misses thirteen wafers.", "not in the facts: 13"),
    (GOOD + " It misses twenty-five.", "not in the facts: 25"), (GOOD + " It misses a hundred.", "not in the facts: 100"),
    (GOOD + " It misses 1 wafer.", "not in the facts: 1")])
def test_a_false_draft_is_replaced_and_says_why(monkeypatch, text, why):
    answer(monkeypatch, text)
    got = note()
    assert got["by"] == "rules" and why in got["line"]


def test_hold_inside_another_word_is_not_the_decision():
    f = notes.facts("fen", Settings())
    assert "does not say" in notes.problem("Fenwick Ridge: the threshold is fine. Today's limits stay on.", f)
    f = notes.facts("east", Settings())
    assert notes.problem(GOOD + " Its threshold is unchanged.", f) == ""


def test_a_draft_that_leaves_out_unfinished_work_is_refused():
    f = notes.facts("corran", Settings(work=["window"]))
    assert "work that must be finished first" in notes.problem("Corran Flats: Alarms on. Switch it on now.", f)
    assert notes.problem("Corran Flats: Alarms on, once this is done: fix which readings the product takes.", f) == ""


@pytest.mark.parametrize("text, status", [("", 200), (None, 200), (GOOD, 500)])
def test_a_broken_model_answer(monkeypatch, text, status):
    answer(monkeypatch, text, status)
    assert "did not answer" in note()["line"]


@pytest.mark.parametrize("url", ["http://127.0.0.1:9", "not an address", "http://[bad"])
def test_a_dead_gateway(monkeypatch, url):
    monkeypatch.setenv("LLM_GATEWAY_URL", url)
    assert "did not answer" in note()["line"]


def test_the_rule_written_note_passes_its_own_check():
    for work in ([], ["window"], ["window", "own:brack", "own:dun", "keep:east", "upgrade:fen"]):
        for fab in desk.FAB:
            f = notes.facts(fab, Settings(work=work))
            assert notes.problem(notes.template(f), f) == ""
