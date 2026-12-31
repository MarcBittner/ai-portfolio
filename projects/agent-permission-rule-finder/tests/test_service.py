import hashlib
import json
from pathlib import Path

import jsonschema
import pytest
from fastapi.testclient import TestClient

from rulefinder.api import app
from rulefinder.data import LOG, REQUESTS
from rulefinder.service import CHECK_FILE, check

client = TestClient(app)
SCHEMA = json.loads((Path(__file__).parent / "data" / "claude-code-settings.schema.json").read_text())
STATES = [(i, loosened) for i in REQUESTS for loosened in (False, True)]


def ask(request_id, loosened=False):
    return client.post("/api/check", json={"request_id": request_id, "loosened": loosened}).json()


def test_there_are_six_requests_and_sixty_recorded_ones():
    assert len(client.get("/api/requests").json()) == 6
    assert len(LOG) == 60


@pytest.mark.parametrize("request_id,word,level", [
    ("push-main", "Stopped", "firm"), ("install", "Ask a person first", "team"),
    ("records", "Stopped", "business unit"), ("new-ticket", "Ask a person first", "use case"),
    ("warehouse", "Stopped", "team"), ("docs", "Allowed", "firm"),
])
def test_each_request_is_decided_by_one_rule_on_one_level(request_id, word, level):
    answer = ask(request_id)["answer"]
    assert (answer["word"], answer["rule"]["level"]) == (word, level)
    assert answer["rule"]["why"]


def test_the_firm_no_survives_the_team_lead_and_says_why():
    after = ask("push-main", True)
    assert after["answer"]["word"] == "Stopped"
    assert "Bash(git push * main)" in after["change"]["explanation"]
    assert after["change"]["log"] == {"total": 60, "changed": 0, "rows": []}
    made = json.loads(after["file"])["permissions"]
    assert "Bash(git push origin main)" in made["allow"] and "Bash(git push * main)" in made["deny"]


def test_an_open_rule_changes_the_answer_and_the_log_is_recounted():
    after = ask("install", True)
    assert after["answer"]["word"] == "Allowed"
    assert after["change"]["log"]["changed"] == 8
    assert {r["request"] for r in after["change"]["log"]["rows"]} == {
        "npm install date-fns", "npm install zod", "npm install vitest"}


def test_loosening_stops_at_the_level_above():
    assert ask("warehouse", True)["answer"]["word"] == "Ask a person first"
    assert ask("records", True)["answer"]["rule"]["level"] == "business unit"


def test_one_visitors_change_is_not_seen_by_the_next():
    first = ask("install")
    ask("install", True)
    assert ask("install") == first


@pytest.mark.parametrize("request_id,loosened", STATES)
def test_the_made_file_passes_the_published_schema(request_id, loosened):
    jsonschema.Draft7Validator(SCHEMA).validate(json.loads(check(request_id, loosened)["file"]))


@pytest.mark.parametrize("request_id,loosened", STATES)
def test_claude_code_itself_gave_the_same_answer_with_this_very_file(request_id, loosened):
    made = check(request_id, loosened)
    run = json.loads(CHECK_FILE.read_text())["runs"][f"{request_id}:{'after' if loosened else 'before'}"]
    assert run["settings_sha256"] == hashlib.sha256(made["file"].encode()).hexdigest(), "record the check again"
    assert made["claude"]["effect"] == made["answer"]["effect"]


def test_download_and_bad_input():
    r = client.get("/api/settings/install?loosened=true")
    assert "managed-settings.json" in r.headers["content-disposition"] and "Bash(npm install *)" in r.json()[
        "permissions"]["allow"]
    assert client.post("/api/check", json={"request_id": "nope"}).status_code == 422
    assert client.post("/api/check", json={"request_id": "x" * 500}).status_code == 422
    assert client.get("/api/settings/nope").status_code == 422
    assert client.get("/health").status_code == 200


def test_already_allowed_request_says_so():
    assert check("docs", True)["change"]["explanation"].startswith("It was already")
