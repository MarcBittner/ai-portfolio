"""The file itself: Microsoft's public schema is loose, so these checks are our own."""

import copy
import json
import os
import re
import urllib.request

import pytest

from changeornew.world import FLOW, RECORDED, ROOT

KINDS = {"Compose", "Query", "Select", "ParseJson", "Http", "OpenApiConnection", "OpenApiConnectionWebhook",
         "If", "Scope", "Terminate"}


def blocks(actions):
    """Every level of the file: the actions that may name each other in runAfter."""
    yield actions
    for action in actions.values():
        for inner in (action.get("actions"), action.get("else", {}).get("actions")):
            if inner:
                yield from blocks(inner)


ACTIONS = {name: action for block in blocks(FLOW["actions"]) for name, action in block.items()}


def test_action_names_are_unique():
    assert len(ACTIONS) == sum(len(block) for block in blocks(FLOW["actions"]))


def test_every_run_after_names_an_action_beside_it():
    for block in blocks(FLOW["actions"]):
        for name, action in block.items():
            assert set(action.get("runAfter", {})) <= set(block) - {name}, name


def test_every_expression_points_to_an_output_and_a_parameter_that_exist():
    text = json.dumps(FLOW["actions"])
    assert set(re.findall(r"(?:outputs|body|result)\('([^']+)'\)", text)) <= set(ACTIONS)
    assert set(re.findall(r"parameters\('([^']+)'\)", text)) <= set(FLOW["parameters"])


def test_only_kinds_the_runner_knows():
    assert {action["type"] for action in ACTIONS.values()} <= KINDS


def test_no_secret_stands_in_the_file():
    secret = [name for name, p in FLOW["parameters"].items() if p["type"].startswith("Secure")]
    assert {"claudeApiKey", "ironcladToken"} <= set(secret)
    assert all(not FLOW["parameters"][name].get("defaultValue") for name in secret)
    text = (ROOT / "flow/intake-flow.json").read_text()
    assert not re.search(r"sk-ant-|Bearer [A-Za-z0-9]{8}|AccountKey=|sig=[A-Za-z0-9%]{10}", text)


def test_the_call_that_opens_a_contract_is_never_retried():
    assert ACTIONS["Launch"]["inputs"]["retryPolicy"] == {"type": "none"}


def test_the_failure_scope_runs_when_the_work_scope_fails_or_times_out():
    assert ACTIONS["Catch"]["runAfter"] == {"Try": ["Failed", "TimedOut"]}


def test_recorded_answers_were_made_with_the_prompt_and_schema_in_the_file():
    body = ACTIONS["Ask_Claude"]["inputs"]["body"]
    assert body["system"] == RECORDED["system"]
    assert body["output_config"]["format"] == {"type": "json_schema", "schema": RECORDED["schema"]}


@pytest.mark.skipif(not os.environ.get("MS_WORKFLOW_SCHEMA"), reason="set MS_WORKFLOW_SCHEMA to the schema's address")
def test_against_microsofts_public_schema():
    jsonschema = pytest.importorskip("jsonschema")
    where = os.environ["MS_WORKFLOW_SCHEMA"]
    with urllib.request.urlopen(where, timeout=30) as reply:
        schema = json.load(reply)
    # The schema is Logic Apps'. It does not describe Power Automate's connector steps, so those are stood in for.
    flow = copy.deepcopy(FLOW)
    flow["triggers"] = {"timer": {"type": "Recurrence", "recurrence": {"frequency": "Minute", "interval": 5}}}
    for block in blocks(flow["actions"]):
        for action in block.values():
            if action["type"].startswith("OpenApiConnection"):
                action["type"] = "Compose"
    jsonschema.validate(flow, schema)


def test_the_call_to_claude_sends_the_api_version_anthropic_publishes():
    assert ACTIONS["Ask_Claude"]["inputs"]["headers"]["anthropic-version"] == "2023-06-01"
