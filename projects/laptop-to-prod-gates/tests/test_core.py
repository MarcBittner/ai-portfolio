import pytest

from promogates import cli, engine, llm, samples
from promogates.evaluate import evaluate


def failed(files, target="prod"):
    return {g["id"] for g in engine.run(files, target)["gates"] if not g["passed"]}


def test_labelled_breakages():
    result = evaluate()
    assert result["passed"], [r for r in result["rows"] if not r["ok"]]


def test_samples():
    assert failed(samples.clean()) == set()
    assert failed(samples.messy_api()) == {"toolchain", "pinned-deps", "secrets", "config-parity", "k8s-baseline"}
    assert failed(samples.worker()) == {"same-image", "event-safety", "observability"}


def test_later_environments_do_not_block_earlier_ones():
    assert "secrets" not in failed(samples.messy_api(), "staging")


def test_promotion_needs_green_gates_and_a_prod_approver():
    assert not engine.promote(samples.messy_api(), "prod", "lee")["promoted"]
    assert not engine.promote(samples.clean(), "prod", " ")["promoted"]
    assert engine.promote(samples.clean(), "prod", "lee")["promoted"]
    assert engine.promote(samples.clean(), "dev", "")["promoted"]


@pytest.mark.parametrize("bad", ["a: [", "- a list"])
def test_bad_yaml_is_reported(bad):
    files = samples.clean() | {"helm/values-prod.yaml": bad}
    with pytest.raises(engine.BadFile):
        engine.run(files, "prod")


def test_cli_gives_the_same_verdict_as_the_library(tmp_path, capsys):
    assert cli.main(["sample", "visit-scheduler", str(tmp_path)]) == 0
    assert cli.main(["check", str(tmp_path)]) == 1
    assert engine.run(samples.messy_api(), "prod")["verdict_id"] in capsys.readouterr().out
    assert cli.main(["check", str(tmp_path / "nothing")]) == 2


def test_model_reply_must_stay_inside_the_findings():
    facts = "secrets in helm/values-prod.yaml: DATABASE_URL is a literal value in prod."
    assert llm.grounded("Move DATABASE_URL out of helm/values-prod.yaml.", facts)
    assert not llm.grounded("Edit config.py first.", facts)
    assert not llm.grounded("This affects 40 users.", facts)


def test_list_markers_are_not_invented_numbers():
    from promogates.llm import grounded

    assert grounded("1. Fix the secret. 2) Add a replica.", "one replica, literal secret")
    assert not grounded("Run 7 replicas.", "one replica in prod")
