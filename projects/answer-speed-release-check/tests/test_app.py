from fastapi.testclient import TestClient

from speedcheck.app import app

client = TestClient(app)


def measure(change, source="ok", question="q28"):
    reply = client.post("/api/measure", json={"question": question, "change": change, "source": source})
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_health_page_and_options():
    assert client.get("/health").status_code == 200
    assert "Measure the change" in client.get("/").text
    options = client.get("/api/options").json()
    assert len(options["questions"]) == 40 and set(options["changes"]) == {"side", "small", "skip"}


def test_side_by_side_is_faster_and_loses_no_right_answer():
    result = measure("side")
    assert result["totals"]["after"]["first_word_s"] < result["totals"]["before"]["first_word_s"]
    assert (result["totals"]["before"]["right"], result["totals"]["after"]["right"]) == (40, 40)
    assert result["worse"] == [] and result["verdict"]["release"] is True
    assert result["compare"]["seen"] == "no difference can be seen"


def test_skipping_the_check_names_the_question_that_got_worse():
    result = measure("skip", question="q39")
    assert [item["id"] for item in result["worse"]] == ["q39"]
    assert result["example"]["before"]["checked"]["right"] and not result["example"]["after"]["checked"]["right"]


def test_an_outage_run_gives_no_release_decision():
    result = measure("side", "down")
    assert result["verdict"]["decided"] is False and result["verdict"]["release"] is False
    assert result["note"] is False


def test_a_source_that_fails_once_costs_the_slow_pipeline_more_answers():
    result = measure("side", "once")
    assert result["totals"]["before"]["missing"] > result["totals"]["after"]["missing"] == 0


def test_a_missing_part_is_said_not_guessed():
    example = measure("side", "down", "q1")["example"]["after"]
    assert example["missing"] and not example["checked"]["right"]
    assert "fire" not in example["answer"].lower()


def test_the_same_request_gives_the_same_numbers():
    assert measure("small") == measure("small")


def test_only_the_listed_choices_are_accepted():
    for body in ({"question": "q99", "change": "side"}, {"question": "q1", "change": "rm"},
                 {"question": "q1", "change": "side", "source": "x"}, {}):
        assert client.post("/api/measure", json=body).status_code == 422
