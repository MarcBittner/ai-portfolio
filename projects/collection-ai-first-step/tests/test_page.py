"""What a visitor gets: one input, one run, the words filled by code."""

from fastapi.testclient import TestClient

from collection import service
from collection.api import app

client = TestClient(app)


def test_health_and_first_page():
    assert client.get("/health").json() == {"status": "ok"}
    page = client.get("/").text
    assert "Which step of making a collection should AI take first?" in page
    assert page.count('name="step"') == 4 and page.count("Run the collection") >= 1


def test_only_the_four_drafting_steps_can_be_run():
    for step in ("review", "sample", "fit", "", "x" * 100):
        assert client.get("/api/run", params={"step": step}).status_code == 422
        assert client.get("/playbook", params={"step": step}).status_code == 422


def test_the_path_before_a_run_is_the_one_the_run_compares_with():
    first = {s["key"]: s for s in client.get("/api/start").json()["path"]}
    r = client.get("/api/run", params={"step": "tech"}).json()
    for old in r["before_path"]:
        assert (first[old["key"]]["hours"], first[old["key"]]["waiting"]) == (old["hours"], old["waiting"])


def test_every_choice_runs_and_says_nothing_empty():
    for step in ("concept", "tech", "pictures", "linesheet"):
        r = client.get("/api/run", params={"step": step}).json()
        assert r["headline"].startswith(r["name"]) and "None" not in str(r["headline"] + r["answer"])
        assert len(r["path"]) == 8
        change = r["ready"]["after"] - r["ready"]["before"]
        assert ("not one more" in r["headline"]) == (change == 0)
        book = client.get("/playbook", params={"step": step}).text
        assert "{{" not in book and book.count("This is no legal advice") == 1


def test_record_is_the_one_the_page_reads():
    text = client.get("/last-season.csv").text
    assert text.startswith("style,step,round,who,hours,arrived,begun,left,sent_back")
    assert len({line.split(",")[0] for line in text.splitlines()[1:]}) == 48


def test_brand_on_the_page_is_ordinary():
    p = service.brand()
    per_step = {s: sum(v.values()) for s, v in p.work.items()}
    assert max(per_step, key=per_step.get) == "pictures"
    assert p.people["tech_designer"][0] == 2


def test_sentences_for_the_other_answers():
    same = {"choices": {}, "answer": {"kind": "none", "reason": "factory"}}
    assert service.answer_line("tech", same).startswith("No step brings more styles by March 9")
    close = {"choices": {}, "answer": {"kind": "close", "steps": ["tech", "pictures"]}}
    assert "try both on 8 styles" in service.answer_line("tech", close)


def test_the_playbook_does_not_recommend_a_step_the_run_does_not():
    assert service.first_sentence("pictures", "Selling pictures", {"kind": "step", "step": "tech"}).startswith(
        "Do not start here")
    assert service.first_sentence("tech", "Tech pack", {"kind": "step", "step": "tech"}).startswith("Let AI draft")
    assert "hours only" in service.first_sentence("tech", "Tech pack", {"kind": "none"})
