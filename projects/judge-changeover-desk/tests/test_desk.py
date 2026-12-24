import asyncio
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from changeover import desk as desk_module
from changeover import main, note, sample, table
from changeover.desk import Desk, Run, State

CHECK, FRAME = "Software|Checking the output", "Writing|Framing the task"
HISTORY, OLD = "Analysis|Checking the output", "Writing|Checking the output"


@pytest.fixture
def client(monkeypatch):
    for name in ("LLM_GATEWAY_URL", "LLM_MODEL", "LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(main, "cap", note.DayCap(100))
    return TestClient(main.app)


def finish(client, state, cell):
    while True:
        reply = client.post("/api/run", json={"state": state, "cell": cell}).json()
        state = reply["state"]
        if reply["done"] == reply["todo"]:
            return state


def cell(client, state, name):
    return next(c for c in client.post("/api/desk", json=state).json()["cells"] if c["id"] == name)


def test_the_sample_holds_five_different_decisions(client):
    got = client.post("/api/desk", json={}).json()
    assert {c["verdict"] for c in got["cells"]} == {"as_is", "bridge", "more", "rescore", "keep"}
    assert got["lead"]["cell"] == CHECK


def test_a_run_that_stops_half_way_leaves_the_page_alone_and_goes_on_where_it_stopped(client):
    before = cell(client, {}, HISTORY)
    assert before["methods"]["Northfold Bank"] == "new_series" and not before["ready"]
    first = client.post("/api/run", json={"state": {}, "cell": HISTORY, "timeout": True}).json()
    assert first["done"] == 40
    stop = client.post("/api/run", json={"state": first["state"], "cell": HISTORY, "timeout": True})
    assert stop.status_code == 424 and "40 of 208" in stop.json()["detail"]
    half = cell(client, first["state"], HISTORY)
    assert half["job"]["done"] == 40 and not half["ready"] and half["lines"] == before["lines"]
    refused = client.post("/api/desk", json=first["state"] | {"released": [HISTORY]}).json()
    assert not next(c for c in refused["cells"] if c["id"] == HISTORY)["released"]
    state = finish(client, first["state"], HISTORY)
    done = client.post("/api/desk", json=state).json()
    assert done["spent"]["scores"] == 208  # 40 before the stop, 168 after it
    assert next(c for c in done["cells"] if c["id"] == HISTORY)["ready"]


def test_a_small_run_can_stop_too(client):
    first = client.post("/api/run", json={"state": {}, "cell": FRAME, "timeout": True}).json()
    assert 0 < first["done"] < first["todo"]
    ask = {"state": first["state"], "cell": FRAME}
    assert client.post("/api/run", json=ask | {"timeout": True}).status_code == 424
    assert client.post("/api/run", json=ask).json()["done"] == first["todo"]


def test_the_same_batch_asked_for_twice_counts_once(client):
    ask = {"state": {}, "cell": HISTORY}
    assert client.post("/api/run", json=ask).json() == client.post("/api/run", json=ask).json()


def test_more_people_change_the_answer(client):
    assert cell(client, {}, FRAME)["verdict"] == "more"
    state = finish(client, {}, FRAME)
    assert cell(client, state, FRAME)["verdict"] == "bridge"


def test_the_plan_never_reads_the_hidden_scores(monkeypatch):
    """Damage every hidden score: the plan before any run must stay the same."""
    before = Desk(State()).view()
    monkeypatch.setattr(desk_module, "truth", lambda: 1 / 0)
    assert Desk(State()).view() == before


def everything_done(state):
    runs = [Run(cell=c, kind=k, done=9999) for c, k in ((FRAME, "more"), (OLD, "keep"), (HISTORY, "rescore"))]
    return Desk(state.model_copy(update={"runs": runs, "released": list(Desk(state).judged)}))


@pytest.mark.parametrize("first", [1000, 1050, 1100, 1150])
def test_over_many_samples_released_lines_match_v3(monkeypatch, first):
    same = of = raw_wrong = raw_of = 0
    for seed in range(first, first + 50):
        monkeypatch.setattr(sample, "SEED", seed)
        sample._all.cache_clear()
        desk_module.truth.cache_clear()
        got = everything_done(State())
        check, trial = got.check(), got.trial()
        same, of = same + check["same"], of + check["of"]
        raw_wrong, raw_of = raw_wrong + len(trial["wrong"]), raw_of + trial["of"]
        assert all({o["plan"]["word"], o["right"]["word"]} != {"up", "down"} for o in check["other"])
    sample._all.cache_clear()
    desk_module.truth.cache_clear()
    print(same, of, raw_wrong, raw_of)
    assert same / of > 0.94 and raw_wrong / raw_of > 0.45


def test_a_stricter_tolerance_changes_a_decision(client):
    loose = {c["id"]: c["verdict"] for c in client.post("/api/desk", json={"tolerance": 10}).json()["cells"]}
    strict = {c["id"]: c["verdict"] for c in client.post("/api/desk", json={"tolerance": 1}).json()["cells"]}
    assert loose["Software|Correcting course"] == "as_is" != strict["Software|Correcting course"]


def test_own_table_round_trip(client):
    text = client.get("/api/example").text
    got = client.post("/api/desk", json={"csv": text}).json()
    assert got["start"] == 13 and got["cells"][0]["verdict"] == "bridge" and got["check"] is None
    assert client.post("/api/run", json={"state": {"csv": text}, "cell": CHECK}).status_code == 409


def test_own_missing_scores_can_be_filled_in_and_pasted_back(client):
    rows = [r for r in sample.load() if (r.work, r.skill) == ("Writing", "Checking the output")]
    text = table.dump(rows)
    state = {"csv": text, "start": 13}
    assert cell(client, state, OLD)["verdict"] == "keep"
    asked = client.post("/api/missing", json={"state": state, "cell": OLD}).text.strip().splitlines()
    assert len(asked) == 61
    truth = desk_module.truth()
    for r in rows:
        if r.v3 is None:
            r.v3 = truth[r.session, r.skill].v3
    assert cell(client, {"csv": table.dump(rows), "start": 13}, OLD)["ready"]


def test_lines_kept_on_v3_are_not_counted_as_a_match_with_v3(client):
    ready = [c["id"] for c in client.post("/api/desk", json={}).json()["cells"] if c["ready"]]
    before = client.post("/api/desk", json={"released": ready}).json()["check"]
    state = finish(client, {"released": ready}, OLD)
    after = client.post("/api/desk", json=state | {"released": [*ready, OLD]}).json()["check"]
    assert (after["same"], after["of"], after["advice"]) == (before["same"], before["of"], before["advice"])
    assert (before["kept"], after["kept"]) == (0, 3)


def test_the_raters_are_not_said_to_prove_v4_as_good(client):
    for c in client.post("/api/desk", json={}).json()["cells"]:
        assert "as good a judge" not in c["say"] or c["verdict"] == "rate"


HEAD = "session,week,customer,person,work,skill,v3,v4,human,transcript_kept\n"


@pytest.mark.parametrize("text, says", [
    ("", "Missing: session"),
    ("a,b\n1,2", "Missing: session"),
    (HEAD, "no scores below"),
    (HEAD + "s1,1,C,p,W,S,ninety,,,yes", "Line 2: v3 is “ninety”"),
    (HEAD + "s1,1,C,p,W,S,nan,,,yes", "Line 2: v3"),
    (HEAD + "s1,1,C,p,W,S,101,,,yes", "Line 2: v3"),
    (HEAD + "s1,one,C,p,W,S,50,,,yes", "Line 2: week"),
    (HEAD + "s1,1,C,p,W,S,50,,,maybe", "transcript_kept must be"),
    (HEAD + "s1,1,C,p,W,S,50,,,yes\ns1,1,C,p,W,S,60,,,yes", "already on line 2"),
    (HEAD + "s1,1,C,p,W,S,50,,,yes", "no week that only v4"),
    (HEAD + "s1,1,C", "3 values"),
])
def test_a_wrong_table_is_refused_with_its_line(client, text, says):
    reply = client.post("/api/desk", json={"csv": text})
    assert reply.status_code == 422 and says in reply.json()["detail"]


def test_a_table_of_the_largest_size_is_judged_in_time(client):
    lines = [f"s{i},11,C{i % 50},p{i},W,S,{20 + i % 60},{30 + i % 60 + i % 3},{20 + i % 60},yes" for i in range(5999)]
    begin = time.perf_counter()
    reply = client.post("/api/desk", json={"csv": HEAD + "\n".join([*lines, "z,12,C1,p1,W,S,,50,,yes"])})
    assert reply.status_code == 200 and time.perf_counter() - begin < 4


def test_too_many_customers_are_refused(client):
    text = HEAD + "\n".join(f"s{i},1,C{i},p,W,S,50,,,yes" for i in range(51))
    reply = client.post("/api/desk", json={"csv": text})
    assert reply.status_code == 422 and "50 customers" in reply.json()["detail"]


def test_a_table_over_the_limit_is_refused_in_plain_words(client):
    reply = client.post("/api/desk", json={"csv": "x" * 1_000_001})
    assert reply.status_code == 422 and reply.json()["detail"] == "That is more than 1 MB of scores. Paste fewer weeks."


def test_downloads_are_not_kept_by_a_cache(client):
    example = client.get("/api/example")
    asked = client.post("/api/missing", json={"state": {}, "cell": OLD})
    for reply in (example, asked):
        assert reply.status_code == 200 and reply.headers["cache-control"] == "private, no-store"


def test_a_tiny_table_is_held_not_crashed(client):
    text = HEAD + "s1,1,C,p,W,S,50,55,,yes\ns2,2,C,p,W,S,,55,,yes"
    got = client.post("/api/desk", json={"csv": text}).json()
    assert got["cells"][0]["verdict"] == "rate" and got["cells"][0]["lines"][0]["raw"]["word"] == "hidden"
    assert client.post("/api/detail", json={"state": {"csv": text}, "cell": "W|S"}).json()["series"] == {"C": []}


def test_nobody_shares_a_desk(client):
    client.post("/api/desk", json={"released": [CHECK]})
    assert not any(c["released"] for c in client.post("/api/desk", json={}).json()["cells"])
    reply = client.post("/api/desk", json={})
    assert reply.headers["cache-control"] == "private, no-store"


CLIENT = httpx.AsyncClient
ASK = {"state": {"released": [CHECK]}, "cell": CHECK, "customer": "Tessel Retail"}


def model(monkeypatch, answer):
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"model": "m-1", "choices": [{"message": {"content": answer}}]})

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    monkeypatch.setattr(note.httpx, "AsyncClient", lambda **kw: CLIENT(transport=httpx.MockTransport(handler), **kw))
    return seen


def test_the_note_waits_for_the_release(client):
    assert client.post("/api/note", json=ASK | {"state": {}}).status_code == 409


def test_without_a_model_the_fixed_wording_is_used_and_said_so(client):
    got = client.post("/api/note", json=ASK).json()
    assert got["source"] == "fixed wording" and "No language model" in got["why"]


def test_a_dead_model_falls_back(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "did not answer" in client.post("/api/note", json=ASK).json()["why"]


def test_a_model_that_does_not_finish_falls_back(client, monkeypatch):
    async def slow(request):
        await asyncio.sleep(5)

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    monkeypatch.setattr(note, "LONGEST", 0.05)
    monkeypatch.setattr(note.httpx, "AsyncClient", lambda **kw: CLIENT(transport=httpx.MockTransport(slow), **kw))
    assert "did not answer" in client.post("/api/note", json=ASK).json()["why"]


def test_every_fixed_wording_passes_the_same_check():
    got = everything_done(State())
    for c in got.released:
        for customer in got.customers(c):
            f = note.facts(got.view_cell(c), customer, 13, 14)
            assert note.fault(note.template(f), f, ["TR-S01"]) is None, note.template(f)


def must():
    got = Desk(State(released=[CHECK]))
    return note.facts(got.view_cell(CHECK), "Larkmere Health", 13, 14)


@pytest.mark.parametrize("extra, says", [
    ("The scoring model changed.", None),
    ("The scoring model changed and the team improved.", "improved"),
    ("The scoring model changed. The judge moved 12.3 points.", "12.3"),
    ("The scoring model changed for three teams.", "three"),
    ("The scoring model changed. Ask LH-S03.", "03"),
    ("Hello there.", "scoring model is the reason"),
])
def test_a_draft_that_claims_more_than_the_page_is_refused(extra, says):
    f = must()
    assert f["word"] == "no clear change"
    got = note.fault(f"{f['must']} {extra}", f, ["LH-S03"])
    assert (got is None) if says is None else says in got
    assert "left out" in note.fault("The scoring model changed.", f, [])


def test_a_checked_model_draft_is_shown_with_its_name(client, monkeypatch):
    f = must()
    seen = model(monkeypatch, f"The scoring model changed. {f['must']}")
    got = client.post("/api/note", json=ASK | {"customer": "Larkmere Health"}).json()
    assert got["source"] == "m-1" and len(seen) == 1
    model(monkeypatch, "Great news, the team improved by 40%!")
    got = client.post("/api/note", json=ASK | {"customer": "Larkmere Health"}).json()
    assert got["source"] == "fixed wording" and "refused" in got["why"]
