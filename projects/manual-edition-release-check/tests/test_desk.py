"""The release, the refusal and the recovery, against a real MLflow store and registry."""

import threading
import time

import mlflow
import pytest

from editioncheck import desk as desk_module
from editioncheck import writer
from editioncheck.desk import Conflict, Desk
from editioncheck.manual import fingerprint, read_pages


def alias(desk, visitor):
    """Read the champion alias straight from the registry."""
    return int(mlflow.MlflowClient().get_model_version_by_alias(desk.model_name(visitor), "champion").version)


def test_first_visit_new_edition_is_built_and_held(seeded):
    s = seeded.state("aa01")
    assert s["serving"]["version"] == 3 and alias(seeded, "aa01") == 3
    assert s["latest"]["version"] == 4 and not s["latest"]["released"]
    assert s["question"]["safety"] and "answer" in s["question"]["failed"]
    assert "lock out" in s["question"]["old"]["answer"].lower()
    assert "lock out" not in s["question"]["new"]["answer"].lower()
    assert seeded.ask("aa01", "q01")["serving"]["version"] == 3


def test_refused_refused_released_rolled_back(seeded):
    v = "bb02"
    first = seeded.build(v, "section")
    assert not first["latest"]["released"] and alias(seeded, v) == 3
    second = seeded.build(v, "attach")
    assert not second["latest"]["released"] and alias(seeded, v) == 3
    assert [r for r in second["latest"]["reasons"] if r["rule"] == "safety"]
    third = seeded.build(v, "restore")
    new = third["latest"]["version"]
    assert third["latest"]["released"] and alias(seeded, v) == new == 7
    assert third["latest"]["scores"] == {"search": 30, "grounding": 30, "answer": 30}
    asked = seeded.ask(v, "q01")
    assert asked["serving"]["version"] == new and "lock out" in asked["serving"]["answer"].lower()
    back = seeded.rollback(v)
    assert back["serving"]["version"] == 3 == alias(seeded, v) == seeded.ask(v, "q01")["serving"]["version"]
    # another visitor never saw any of it
    assert seeded.state("cc03")["latest"]["version"] == 4 and alias(seeded, "cc03") == 3


def test_each_build_is_a_run_with_parameters_and_traces(seeded):
    s = seeded.build("dd04", "section")
    version = mlflow.MlflowClient().get_model_version(seeded.model_name("dd04"), str(s["latest"]["version"]))
    run = mlflow.MlflowClient().get_run(version.run_id)
    assert run.data.params["fingerprint"] == fingerprint(read_pages("2"))
    assert run.data.params["cut"] == "section"
    assert run.data.metrics["answer_passed"] == s["latest"]["scores"]["answer"]
    trace = mlflow.get_trace(seeded.results(version.run_id)[0]["trace_id"])
    assert {"search", "answer"} <= {span.name for span in trace.data.spans}


def test_an_older_index_is_rebuilt_exactly_from_its_table_version(seeded):
    for edition in ("1", "2", "2-corrected"):
        assert fingerprint(seeded.pages(edition)) == fingerprint(read_pages(edition))


def test_the_same_input_gives_the_same_version(seeded):
    v = "ee05"
    one = seeded.build(v, "section")["latest"]
    seeded.reset(v)
    again = seeded.build(v, "section")["latest"]
    assert (one["version"], one["scores"]) == (again["version"], again["scores"])
    with pytest.raises(Conflict):
        seeded.build(v, "section")


def test_two_presses_at_once_register_one_version(seeded):
    v, errors = "ff06", []

    def press():
        try:
            seeded.build(v, "attach")
        except Conflict as e:
            errors.append(e)

    threads = [threading.Thread(target=press) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    versions = mlflow.MlflowClient().search_model_versions(f"name='{seeded.model_name(v)}'")
    assert len(versions) == 5 and len(errors) == 1


def test_a_restart_keeps_the_champion(seeded):
    v = "ab07"
    for repair in ("section", "attach", "restore"):
        seeded.build(v, repair)
    assert Desk(seeded.folder).state(v)["serving"]["version"] == 7


@pytest.mark.parametrize("trouble", ["raises", "too slow"])
def test_failed_or_timed_out_answers_count_as_failed_then_a_retry_recovers(seeded, monkeypatch, trouble):
    v = "cd08" if trouble == "raises" else "cd09"
    real = writer.recorded

    def bad(question, passages):
        if trouble == "raises":
            raise TimeoutError("the model did not answer")
        time.sleep(0.2)
        return real(question, passages)

    monkeypatch.setattr(writer, "recorded", bad)
    monkeypatch.setattr(desk_module, "BUILD_SECONDS", 1.0)
    s = seeded.build(v, "section")
    assert not s["latest"]["released"] and s["latest"]["lost_answers"] > 0
    assert s["latest"]["scores"]["answer"] <= 30 - s["latest"]["lost_answers"]
    assert alias(seeded, v) == 3
    monkeypatch.undo()
    # a build with lost answers is not kept as the verdict on that recipe
    retry = seeded.build(v, None)
    assert retry["latest"]["lost_answers"] == 0 and retry["latest"]["scores"]["answer"] == 28


def test_a_live_model_that_fails_gives_the_rule_answer_and_says_so(seeded, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    a = seeded.ask("ee10", "q02")["serving"]
    assert a["writer"] == "rule" and "did not answer" in a["note"]


def test_every_prompt_a_visitor_can_reach_has_a_recorded_answer(seeded):
    assert seeded.missing_recordings() == []


def test_the_store_returns_to_its_first_state_before_it_grows_without_end(seeded, monkeypatch):
    seeded.build("aa11", "section")
    monkeypatch.setattr(desk_module, "MAX_BUILDS", seeded.builds)
    s = seeded.build("bb12", "section")
    assert s["latest"]["version"] == 5 and seeded.model_name("aa11") == desk_module.BASE
    assert seeded.state("aa11")["latest"]["version"] == 4
    assert seeded.ask("aa11", "q01")["serving"]["version"] == 3
