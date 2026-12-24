import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from modulegate import sample
from modulegate.__main__ import main as cli
from modulegate.main import app

client = TestClient(app)
SAMPLE = Path(sample.__file__).parent


def draft(**changes):
    s = client.get("/api/sample").json()
    return {**s, **changes}


def test_check_the_sample():
    assert client.get("/health").status_code == 200
    r = client.post("/api/check", json=draft())
    assert r.status_code == 200 and r.json()["decision"]["status"] == "stop"


def test_two_visitors_do_not_see_each_other():
    mine, yours = draft(), draft(version="4.0.0", workspaces=draft()["workspaces"][:1])
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda d: client.post("/api/check", json=d).json(), [mine, yours] * 6))
    assert {json.dumps(g) for g in got[::2]} == {json.dumps(got[0])}
    assert {(g["decision"]["status"], len(g["workspaces"])) for g in got[1::2]} == {("hold", 1)}


def test_wrong_input_gets_a_plain_answer():
    r = client.post("/api/check", json=draft(candidate={"main.tf": 'resource "a" "b" {'}))
    assert r.status_code == 422 and r.json()["file"] == "candidate main.tf" and r.json()["line"] == 1
    assert client.post("/api/check", json=draft(version="new")).status_code == 422
    assert client.post("/api/check", content=b"{").status_code == 422
    twice = draft()["workspaces"][:1] * 2
    assert "same name" in client.post("/api/check", json=draft(workspaces=twice)).json()["error"]


def test_a_refused_request_does_not_repeat_the_state():
    bad = draft(workspaces=[{"name": "", "main": "", "state": "hunter2"}])
    r = client.post("/api/check", json=bad)
    assert r.status_code == 422 and "hunter2" not in r.text


@pytest.mark.parametrize(("bad", "words"), [
    ({"candidate": {"a(1).tf": "x"}}, "letters, digits"),
    ({"candidate": {f"{i}.tf": "" for i in range(21)}}, "candidate: at most 20"),
    ({"candidate": {"main.tf": "#" * 100_001}}, "candidate main.tf is too long: at most 100,000 characters"),
    ({"workspaces": [{"name": "a", "main": "#" * 40_001, "state": ""}]}, "workspace 1 main is too long"),
    ({"workspaces": [{"name": str(i), "main": "", "state": ""} for i in range(26)]}, "workspaces: at most 25"),
    ({"candidate": None}, "candidate: this is missing or has the wrong shape"),
])
def test_limits_are_told_in_plain_words(bad, words):
    r = client.post("/api/check", json=draft(**bad))
    assert r.status_code == 422 and words in r.json()["error"]


def test_too_large():
    assert client.post("/api/check", content=b"x" * 3_100_000).status_code == 413


DOUBLING = "locals {\n  a0 = \"xxxxxxxx\"\n" + "".join(
    f'  a{i} = "${{local.a{i - 1}}}${{local.a{i - 1}}}"\n' for i in range(1, 60)) + "}\n"
LISTS = "locals {\n  a0 = [1, 2]\n" + "".join(
    f"  a{i} = [local.a{i - 1}, local.a{i - 1}]\n" for i in range(1, 60)) + "}\n"
USE = 'resource "aws_db_instance" "this" {\n  identifier = %s\n}\n'


@pytest.mark.parametrize("text", [
    DOUBLING + USE % "local.a59",
    LISTS + USE % "jsonencode(local.a59)",
    USE % ("(" * 5000 + "1" + ")" * 5000),
    USE % ("[" * 5000),
    USE % ("1" + "+1" * 20000),
    USE % ("-" * 5000 + "1"),
    USE % "length([for i in range(2000) : [for j in range(2000) : [for k in range(2000) : k]]])",
    "a {" * 5000,
    'locals {\n  a = local.b\n  b = local.a\n}\n' + USE % "local.a",
    USE % "local.a" + "locals {\n a = aws_db_instance.this.identifier\n}\n",
    "\n".join(f"moved {{\n  from = aws_x.a{i}\n  to = aws_x.a{i + 1}\n}}" for i in range(1500)) + "\n" + USE % '"a"',
    USE.replace("{", "{\n  count = 1e9") % '"a"',
    'variable "x" {\n  type = object(1)\n  default = 1\n}\n' + USE % "var.x",
])
def test_hostile_code_is_answered_quickly(text):
    start = time.monotonic()
    r = client.post("/api/check", json=draft(candidate={"main.tf": text}))
    assert r.status_code in (200, 422), r.text[:300]
    assert r.status_code == 422 or r.json()["decision"]["status"] == "stop"
    assert time.monotonic() - start < 15


@pytest.mark.parametrize("state", [
    "[]", "null", '{"resources": 1}', '{"resources": [1]}', '{"resources": [{"type": "a"}]}', "[" * 100000,
    '{"resources": [{"module": "module.db", "type": "aws_db_instance", "name": "this", "instances": [null]}]}',
    json.dumps({"resources": [{"module": "module.db", "type": "aws_db_instance", "name": "this",
                               "instances": [{"attributes": [], "index_key": {}}]}]}),
    '{"values": []}', '{"values": {"root_module": {"resources": {"a": 1}}}}',
])
def test_a_broken_state_is_a_message(state):
    one = {**draft()["workspaces"][0], "state": state}
    r = client.post("/api/check", json=draft(workspaces=[one]))
    assert r.status_code == 200 and r.json()["workspaces"][0]["problem"]


def test_the_command_line_blocks_a_pipeline(tmp_path, capsys):
    args = ["--current", str(SAMPLE / "current"), "--candidate", str(SAMPLE / "candidate"), "--from", "3.2.0",
            "--workspaces", str(SAMPLE / "workspaces")]
    assert cli([*args, "--to", "3.3.0", "--moves", str(tmp_path / "moved.tf")]) == 1
    assert "DO NOT PUBLISH 3.3.0" in capsys.readouterr().out
    assert (tmp_path / "moved.tf").read_text().count("moved {") == 2
    assert cli([*args, "--to", "nope"]) == 2
