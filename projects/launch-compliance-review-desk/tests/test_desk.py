import pytest
from fastapi.testclient import TestClient

from launchdesk import bench, llm
from launchdesk.answer import ask
from launchdesk.api import create_app
from launchdesk.corpus import load_sections
from launchdesk.launches import meets
from launchdesk.retrieval import Index, load_model


@pytest.fixture(scope="module")
def model():
    return load_model()


@pytest.fixture(scope="module")
def index(model):
    return Index(load_sections(), model)


@pytest.fixture
def client(model):
    return TestClient(create_app(model))


def test_every_cross_reference_points_to_a_real_section():
    sections = load_sections()
    ids = {s.id for s in sections}
    assert len(ids) == len(sections)
    assert all(r in ids for s in sections for r in s.refs)


def test_follows_a_cross_reference_to_answer_from_both_sections(index):
    r = ask(index, "Which amount triggers information collection for transfers to a self-hosted wallet?")
    assert {"AML 3.2", "AML 3.1"} <= {a["section"] for a in r["answer"]}
    assert any("1,000 USD" in a["text"] for a in r["answer"])


def test_rewrites_everyday_wording(index):
    r = ask(index, "Can an advert promise a sure-fire return?")
    assert any("rewrote" in t for t in r["trace"])
    assert r["answer"][0]["section"] == "MKT 1.1"


def test_declines_what_the_files_do_not_cover(index):
    r = ask(index, "What is the capital requirement for a licensed custodian?")
    assert not r["found"] and r["answer"] == []


def test_benchmark_ranks_the_full_setup_above_keyword_only(index):
    keyword, _, full = bench.run(index)["configs"]
    assert full["success"] > keyword["success"]
    assert full["by_class"]["direct"] == [12, 12]


@pytest.mark.parametrize("rule,value,ok", [("max:3", 3, True), ("max:3", 7, False), ("is_false", True, False),
                                           ("not_guaranteed", "guaranteed", False), ("is_true", True, True)])
def test_rules(rule, value, ok):
    assert meets(rule, value) is ok


def test_sign_off_is_refused_until_reviewed_and_closed(client):
    launch = client.get("/api/launches").json()[2]
    sign = lambda: client.post(f"/api/launches/{launch['id']}/sign", json={"reviewer": "R. One"})
    assert sign().status_code == 409
    for item in launch["items"]:
        url = f"/api/requirements/{item['id']}"
        assert client.post(f"{url}/review", json={"decision": "accept", "reviewer": "R. One"}).status_code == 200
        if item["action_status"] == "open":
            assert client.post(f"{url}/close", json={"reviewer": "R. One", "evidence": "short"}).status_code == 409
            client.post(f"{url}/close", json={"reviewer": "R. One", "evidence": "Campaign terms changed."})
    assert sign().status_code == 200
    log = client.get("/api/audit").json()
    assert log["intact"] and log["entries"][0]["what"] == "signed off launch"


def test_override_needs_a_reason_and_flips_the_finding(client):
    url = "/api/requirements/R1/review"
    assert client.post(url, json={"decision": "reject", "reviewer": "R. One"}).status_code == 409
    item = client.post(url, json={"decision": "reject", "reviewer": "R. One", "note": "Flow skips it on web."}).json()
    assert item["finding"] == "gap" and item["action_status"] == "open"


def test_confirmed_answer_comes_back_and_reset_forgets_it(client):
    q = {"question": "How long are identity records kept?"}
    client.post("/api/keep", json=q | {"reviewer": "R. One"})
    assert client.post("/api/ask", json=q).json()["reviewed"]["reviewer"] == "R. One"
    client.post("/api/reset")
    assert client.post("/api/ask", json=q).json()["reviewed"] is None


def test_draft_check_rejects_invented_numbers_and_uncited_claims():
    passages = {"AML 5.1": "Identity records are kept for 5 years after the relationship ends."}
    good, wrong, bare = llm.check_draft(
        "Identity records are kept for 5 years [AML 5.1]. Identity records are kept for 7 years [AML 5.1]. "
        "Records are kept forever.", passages)
    assert good["supported"] and not wrong["supported"] and not bare["supported"]
    named = llm.check_draft("Per AML 5.1, identity records are kept for 5 years [AML 5.1].", passages)
    assert named[0]["supported"]


def test_draft_without_a_model_says_so(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/draft", json={"question": "How long are identity records kept?"}).json()
    assert r == {"available": False, "reason": "no language model is configured"}
