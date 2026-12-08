import pytest

from estate import evaluate, iac, plan
from estate.classify import place
from estate.data import BAD_TERRAFORM, CYCLE, ESTATE, SMALL
from estate.lint import lint
from estate.model import Estate, EstateError


def est(doc=ESTATE):
    return Estate.parse(doc)


def test_waves_respect_dependencies():
    e = est()
    order = {h: i for i, w in enumerate(e.waves()) for h in w}
    for h in e.hosts:
        for d in h.depends_on:
            assert order[d] < order[h.id]


def test_cycle_is_rejected_with_path():
    with pytest.raises(EstateError, match="cycle"):
        est(CYCLE)


@pytest.mark.parametrize("bad", [{}, {"hosts": []}, {"hosts": [{"id": "X"}]}, {"hosts": [{"id": "a", "role": "nope"}]},
                                 {"hosts": [{"id": "a"}, {"id": "a"}]}, {"hosts": [{"id": "a", "depends_on": ["z"]}]},
                                 {"hosts": [{"id": "a", "ports": [70000]}]}])
def test_bad_estates(bad):
    with pytest.raises(EstateError):
        est(bad)


def test_rules_place_known_roles_and_notes_place_the_rest():
    p = {x["host"]: x["target"] for x in plan.build(est())["placements"]}
    assert p["db-orders"] == "rds" and p["app-02"] == "ecs" and p["app-01"] == "ec2"
    assert p["etl-01"] == "emr" and p["report-01"] == "redshift" and p["files-01"] == "efs"
    assert p["legacy-fax"] == "manual-review"


def test_model_answer_must_be_an_allowed_target():
    h = est().host("etl-01")
    assert place(h, lambda _: ("emr.", "fallback", "cpu")).source == "model"
    bad = place(h, lambda _: ("rm -rf /", "fallback", "cpu"))
    assert bad.source == "keywords" and "not usable" in bad.label


def test_model_failure_falls_back():
    def boom(_):
        raise OSError("down")
    p = place(est().host("etl-01"), boom)
    assert p.source == "keywords" and "unreachable" in p.label


def test_generated_terraform_passes_its_own_lint():
    for doc in (ESTATE, SMALL):
        assert plan.build(est(doc))["lint"] == []


def test_hand_built_terraform_trips_every_rule():
    assert {f.rule for f in lint(BAD_TERRAFORM)} == {"TAG", "ENC", "OPEN", "SECRET", "IMDS", "PUBDB", "BACKUP", "AMI"}


def test_secret_reference_is_not_a_literal():
    text = 'resource "aws_db_instance" "d" {\n  password = var.db_password\n}\n'
    assert all(f.rule != "SECRET" for f in lint(text))


def test_transfer_hours_exact():
    assert iac.transfer_hours(900) == 4.0


def test_artifacts_present_and_consul_skips_manual():
    out = plan.build(est())["artifacts"]
    assert "terraform apply -input=false tfplan" in out["jenkinsfile"]
    assert "legacy-fax" not in out["consul"] and "db-orders" in out["consul"]
    assert "AWS::RDS::DBInstance" in out["cloudformation"] and "terraform only" in out["cloudformation"]


def test_eval_gate_passes_offline():
    r = evaluate.run()
    assert r["gate"] and r["placement"]["correct"] == r["placement"]["total"]
