import csv
import io
import json
import zipfile
from pathlib import Path

import jsonschema
import pytest

from stepcheck import log, workflow
from stepcheck.report import report


@pytest.fixture(scope="module")
def steps(tmp_path_factory):
    return log.load(log.build(tmp_path_factory.mktemp("log") / "log.sqlite"))


@pytest.mark.parametrize("allowed,step_id", [(3, "channel"), (3, "visit"), (3, "split"), (8, "minimum")])
def test_the_definition_scores_the_same_as_the_page(steps, allowed, step_id):
    step = next(s for s in steps if s.id == step_id)
    shown = next(s for s in report(steps, allowed)["steps"] if s["id"] == step_id)
    files = zipfile.ZipFile(io.BytesIO(workflow.package(step, allowed)))
    definition = json.loads(files.read("workflow.json"))
    rows = list(csv.DictReader(io.StringIO(files.read("acceptance_cases.csv").decode())))
    assert len(rows) == 200
    hits = sum(workflow.run(definition, workflow.typed(r)) == r["expected_decision"] for r in rows)
    assert hits == shown["score_all"]


def test_every_action_but_the_first_waits_for_one_before_it(steps):
    definition = json.loads(zipfile.ZipFile(io.BytesIO(workflow.package(steps[0], 3))).read("workflow.json"))
    first, *rest = definition["actions"].values()
    assert first["runAfter"] == {}
    assert all(a["runAfter"] for a in rest)
    assert any(a["type"] == "If" for a in rest)


def test_the_reader_refuses_an_operator_it_does_not_know():
    with pytest.raises(ValueError):
        workflow.truth({"startsWith": ["a", "b"]}, {})


def test_every_download_passes_the_published_schema(steps):
    schema = json.loads((Path(__file__).parent / "schema/workflowdefinition.json").read_text("utf-8-sig"))
    validator = jsonschema.Draft4Validator(schema)
    made = 0
    for step in steps:
        for allowed in (1, 3, 8):
            try:
                body = workflow.package(step, allowed)
            except ValueError:
                continue
            definition = json.loads(zipfile.ZipFile(io.BytesIO(body)).read("workflow.json"))
            assert [e.message[:200] for e in validator.iter_errors(definition)] == []
            made += 1
    assert made
