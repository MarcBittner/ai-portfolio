import json
from pathlib import Path

from paritydesk import hl7
from paritydesk.cases import cases

IRIS = {r["id"]: r["output"] for r in json.loads((Path(__file__).parent / "iris_output.json").read_text())}


def _normal(message):
    return [s.text() for s in hl7.parse(message)]


def test_every_case_was_recorded_on_iris():
    assert sorted(IRIS) == sorted(c["id"] for c in cases())


def test_python_mirror_matches_iris():
    for case in cases():
        got = hl7.transform(case["transform"], case["message"], case["fixes"])
        assert _normal(got) == _normal(IRIS[case["id"]]), case["id"]
