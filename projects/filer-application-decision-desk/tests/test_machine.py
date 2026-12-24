import copy
import json

import pytest

from filerdesk.asl import Machine, StepError
from filerdesk.desk import INFRA
from filerdesk.policy import Policies
from filerdesk.steps import FUNCTIONS

DEFINITION = json.loads((INFRA / "state-machine.asl.json").read_text())


def drive(errors: dict, definition=DEFINITION):
    """errors: state name -> list of error names to raise, one for each try."""
    log = []

    def invoke(function, state, data, attempt):
        queue = errors.get(state, [])
        if queue:
            raise StepError(queue.pop(0), "no")
        return {"outcome": "PASS"}

    machine = Machine(definition)
    end = machine.run({}, "ReadDocument", invoke, lambda s, d: None, lambda s, a, e, w: log.append((s, a, e and e.name, w)))
    return end, log


def test_waits_grow_as_the_file_says():
    end, log = drive({"ReadDocument": ["S3.SlowDown"] * 3})
    assert [entry for entry in log if entry[0] == "ReadDocument"] == [
        ("ReadDocument", 1, "S3.SlowDown", 2),
        ("ReadDocument", 2, "S3.SlowDown", 4),
        ("ReadDocument", 3, "S3.SlowDown", 8),
        ("ReadDocument", 4, None, None),
    ]
    assert (end.how, end.state) == ("WAITING", "WaitForDecision")


def test_a_fourth_failure_goes_to_support():
    end, log = drive({"ReadDocument": ["S3.SlowDown"] * 4})
    assert (end.how, end.failed_at) == ("FAILED", "ReadDocument")
    assert log[-1] == ("ReadDocument", 4, "S3.SlowDown", None)


def test_an_error_nobody_listed_is_not_tried_again():
    end, log = drive({"CheckApplication": ["AccessDenied"]})
    assert end.failed_at == "CheckApplication"
    assert log[-1] == ("CheckApplication", 1, "AccessDenied", None)


def test_changing_the_file_changes_the_run():
    changed = copy.deepcopy(DEFINITION)
    changed["States"]["ReadDocument"]["Retry"][0]["MaxAttempts"] = 1
    end, _ = drive({"ReadDocument": ["S3.SlowDown"] * 2}, changed)
    assert end.how == "FAILED"


def test_a_field_the_runner_does_not_carry_out_is_refused():
    changed = copy.deepcopy(DEFINITION)
    changed["States"]["ReadDocument"]["HeartbeatSeconds"] = 5
    with pytest.raises(ValueError, match="HeartbeatSeconds"):
        Machine(changed)
    changed = copy.deepcopy(DEFINITION)
    changed["States"]["ReadDocument"]["Next"] = "Nowhere"
    with pytest.raises(ValueError, match="Nowhere"):
        Machine(changed)


def test_policies_come_from_the_template():
    p = Policies(INFRA / "template.yaml")
    assert p.allows("ReadDocument", "s3:GetObjectVersion", "arn:aws:s3:::submissions/documents/FA-1001.txt")
    assert not p.allows("ReadDocument", "s3:PutObject", "arn:aws:s3:::submissions/documents/FA-1001.txt")
    assert not p.allows("CheckApplication", "s3:DeleteObject", "arn:aws:s3:::submissions/documents/FA-1001.txt")
    assert not p.allows("Unknown", "s3:GetObject", "arn:aws:s3:::submissions/readings/1.json")
    assert set(p.handlers.values()) == set(FUNCTIONS)
    used = {Machine(DEFINITION).function(n) for n, s in DEFINITION["States"].items() if s["Type"] == "Task"}
    assert used == set(p.handlers)


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["States"]["ReadDocument"]["Retry"][0].update(MaxDelaySeconds=5),
        lambda d: d["States"]["ReadDocument"]["Catch"][0].update(Comment="x"),
        lambda d: d["States"]["RouteDecision"]["Choices"][0].update(IsPresent=True),
        lambda d: d.update(TimeoutSeconds=60),
    ],
)
def test_unknown_fields_deeper_in_the_file_are_refused_too(change):
    changed = copy.deepcopy(DEFINITION)
    change(changed)
    with pytest.raises(ValueError, match="does not carry out"):
        Machine(changed)


def test_a_policy_with_a_condition_is_refused_not_ignored(tmp_path):
    text = (INFRA / "template.yaml").read_text()
    copy_ = tmp_path / "t.yaml"
    copy_.write_text(text.replace("Action: s3:GetObjectVersion", "Condition: {}\n              Action: s3:GetObjectVersion"))
    with pytest.raises(ValueError, match="Condition"):
        Policies(copy_)
