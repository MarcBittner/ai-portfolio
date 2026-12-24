import json
import subprocess
import sys
from pathlib import Path

import pytest

from connectorproof import engine
from connectorproof.engine import BadInput, OldExport, plan, read_export

from .conftest import SMALL, row, small


def did(actions):
    return [a["do"] for a in actions]


def test_a_finding_is_opened_once_and_closed_when_it_is_gone():
    first, state = plan({}, small([row(), row(path="b.py")]), SMALL)
    assert did(first) == ["open", "open"]
    second, state = plan(state, small([row()], at="2026-01-02"), SMALL)
    assert did(second) == ["same", "close"]
    third, state = plan(state, small([row(), row(path="b.py")], at="2026-01-03"), SMALL)
    assert did(third) == ["same", "reopen"]


def test_the_first_date_survives_changes_and_a_reopening():
    _, state = plan({}, small([row()]), SMALL)
    _, state = plan(state, small([row(line=99)], at="2026-01-02"), SMALL)
    _, state = plan(state, small([], at="2026-01-03"), SMALL)
    _, state = plan(state, small([row()], at="2026-01-04"), SMALL)
    assert [f["since"] for f in state["findings"].values()] == ["2026-01-01"]


@pytest.mark.parametrize(("policy", "covered", "expected"), [
    ("close", ("app",), "close"), ("close", (), "close"),
    ("close_if_scanned", ("app",), "close"), ("close_if_scanned", ("other",), "leave open"), ("keep", ("app",), "leave open"),
])
def test_missing_findings(policy, covered, expected):
    _, state = plan({}, small([row()]), SMALL)
    actions, _ = plan(state, small([], covered, "2026-01-02"), {**SMALL, "missing": policy})
    assert did(actions) == [expected]


def test_a_target_that_timed_out_is_not_scanned():
    _, state = plan({}, small([row()]), SMALL)
    doc = small([], ("app",), "2026-01-02")
    doc["targets"][0]["s"] = "timed_out"
    assert did(plan(state, doc, SMALL)[0]) == ["leave open"]


def test_an_export_without_coverage_closes_nothing_when_asked_to_be_careful():
    _, state = plan({}, small([row()]), SMALL)
    assert did(plan(state, small([], at="2026-01-02"), {**SMALL, "coverage": None})[0]) == ["leave open"]


def test_an_older_export_is_refused_and_a_repeat_changes_nothing():
    _, state = plan({}, small([row()], at="2026-01-02"), SMALL)
    with pytest.raises(OldExport, match="undo newer results"):
        plan(state, small([], at="2026-01-01"), SMALL)
    assert did(plan(state, small([row()], at="2026-01-02"), SMALL)[0]) == ["same"]


def test_an_unknown_severity_is_held_and_its_open_ticket_is_not_closed():
    _, state = plan({}, small([row()]), SMALL)
    actions, after = plan(state, small([row(sev="Odd")], at="2026-01-02"), SMALL)
    assert did(actions) == ["hold"]
    assert "Odd" in actions[0]["why"]
    assert [f["status"] for f in after["findings"].values()] == ["open"]


def test_the_key_is_built_before_masking():
    def note(c):
        return f'password = "{c * 8}"'
    spec = {**SMALL, "key": ["rule", "asset", "note"], "mask_secrets": True}
    actions, _ = plan({}, small([row(note=note("a")), row(note=note("b"))]), spec)
    assert did(actions) == ["open", "open"]
    assert all("aaaa" not in json.dumps(a) and "removed" in a["finding"]["detail"] for a in actions if a["row"] == 0)


@pytest.mark.parametrize("value", [
    "AKIAIOSFODNN7EXAMPLE", "-----BEGIN RSA PRIVATE KEY-----", 'api_key: "abcdef123"', "ghp_" + "a" * 36, "eyJhbGciOiJIUzI1.eyJzdWIiOiIxMjM0.sig",
])
def test_known_secrets_are_masked(value):
    assert engine.secret_in(value)
    assert not engine.secret_in(engine.mask(f"x {value} y"))


def test_the_body_of_a_secret_goes_too():
    assert engine.mask("a -----BEGIN PRIVATE KEY-----\nMIIabc\n-----END PRIVATE KEY----- b") == "a [private key removed] b"
    assert "MIIabc" not in engine.mask("-----BEGIN PRIVATE KEY-----\nMIIabc")
    assert engine.mask("eyJhbGciOiJIUzI1.eyJzdWIiOiIxMjM0.sig") == "[web token removed]"


def test_plain_code_is_not_a_secret():
    assert engine.secret_in("password = read_from_vault(name)") is None


@pytest.mark.parametrize(("raw", "says"), [
    ("", "empty"), ('{"rows": [', "cut off"), ("hello", "neither JSON nor a CSV"), ("[" * 100_000, "not complete JSON"),
])
def test_unusable_exports(raw, says):
    with pytest.raises(BadInput, match=says):
        read_export(raw)


def test_csv_and_nested_lists():
    assert read_export("a,b\n1,2\n") == {"rows": [{"a": "1", "b": "2"}]}
    sarif = {"locations": [{"physicalLocation": {"region": {"startLine": 4}}}], "ruleId": "X"}
    assert engine.flatten(sarif) == {"locations.0.physicalLocation.region.startLine": "4", "ruleId": "X"}


def test_the_file_runs_by_itself(tmp_path):
    """Handed over as one file: no package, no other import, state kept between runs."""
    script = tmp_path / "connector.py"
    script.write_text(Path(engine.__file__).read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "spec.json").write_text(json.dumps(SMALL))

    def run(doc):
        (tmp_path / "export.json").write_text(doc if isinstance(doc, str) else json.dumps(doc))
        return subprocess.run([sys.executable, "-I", str(script), "spec.json", "export.json", "state.json"], cwd=tmp_path, capture_output=True, text=True, check=False)

    assert did(json.loads(run(small([row()])).stdout)) == ["open"]
    before = (tmp_path / "state.json").read_text()
    cut = run('{"rows": [')
    assert (cut.returncode, "cut off" in cut.stderr) == (2, True)
    assert run(small([row()], at="2025-12-31")).returncode == 3
    assert (tmp_path / "state.json").read_text() == before
    assert did(json.loads(run(small([], at="2026-01-02")).stdout)) == ["close"]
