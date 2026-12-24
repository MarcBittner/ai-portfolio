import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient

from rollbackpath import ai
from rollbackpath.__main__ import main
from rollbackpath.bundle import SAMPLE, read, sample_files
from rollbackpath.main import app

client = TestClient(app)
GOOD = """```sql
ALTER TABLE feedback ALTER COLUMN channel SET DEFAULT 'unknown', ALGORITHM=INSTANT;
ALTER TABLE staff ADD COLUMN unit_name VARCHAR(80) GENERATED ALWAYS AS (unit_label) VIRTUAL, ALGORITHM=INSTANT;
```"""
RENAME = "ALTER TABLE staff RENAME COLUMN unit_label TO unit_name;"


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    ai._calls.clear()


def post(path, files=None, **more):
    return client.post(path, json={"files": files or sample_files()} | more)


def plan(key="repair", files=None):
    steps = next(o for o in post("/api/advise", files).json()["options"] if o["key"] == key)["steps"]
    return [{"id": s["id"], "skip": False} for s in steps]


def test_skipping_and_putting_back_a_step_over_http():
    steps = plan()
    ddl = next(s for s in steps if s["id"] == "ddl")
    ddl["skip"] = True
    r = post("/api/rehearse", option="repair", steps=steps).json()
    assert not r["rehearsal"]["safe"]
    assert post("/api/runbook", option="repair", steps=steps).status_code == 409
    ddl["skip"] = False
    r = post("/api/rehearse", option="repair", steps=steps).json()
    assert r["rehearsal"]["safe"] and all(c["ok"] for c in r["checks"])


def test_runbook_is_valid_bash_and_holds_the_repair(tmp_path):
    r = post("/api/runbook", option="repair", steps=plan())
    assert r.status_code == 200
    file = tmp_path / "runbook.sh"
    file.write_text(r.text)
    assert subprocess.run([shutil.which("bash"), "-n", str(file)], check=False).returncode == 0
    order = [r.text.index(x) for x in ("--sync-policy none", "restore-secret", "ALGORITHM=INSTANT",
                                       "argocd app rollback feedback-api 213", "--task-definition digest-worker:87",
                                       "--sync-policy automated --auto-prune --self-heal")]
    assert order == sorted(order)
    assert r.text.index("SELECT COUNT(*) FROM feedback") < r.text.index("step '5. Roll api back")


def test_names_from_files_cannot_become_shell_commands():
    files = sample_files()
    files["argocd/application.yaml"] = files["argocd/application.yaml"].replace(
        "name: feedback-api\n", "name: \"x; touch /tmp/owned '\"\n", 1)
    r = post("/api/runbook", files, option="repair", steps=plan(files=files))
    assert "argocd app set 'x; touch /tmp/owned '\"'\"'' --sync-policy none" in r.text


def test_rules_answer_when_no_model_is_connected():
    d = post("/api/draft-repair").json()
    assert d["source"] == "rules" and "No model is connected" in d["note"] and all(c["ok"] for c in d["checks"])


def test_a_good_model_answer_is_used():
    d = ai.draft(read(sample_files()), lambda m: (GOOD, "test model"))
    assert d["source"] == "model" and d["label"] == "test model" and "```" not in d["sql"]


def test_a_bad_answer_goes_back_with_its_errors_and_can_be_corrected():
    asked = []

    def chat(messages):
        asked.append(messages[-1]["content"])
        return (RENAME if len(asked) == 1 else GOOD), "test model"

    assert ai.draft(read(sample_files()), chat)["source"] == "model"
    assert "staff.unit_label is renamed" in asked[1] and "Unknown column 'unit_label'" in asked[1]


@pytest.mark.parametrize("answer", [RENAME, "", "Sorry, I cannot.", "DROP TABLE staff;", GOOD.replace("INSTANT", "COPY")])
def test_a_wrong_model_never_reaches_the_plan(answer):
    d = ai.draft(read(sample_files()), lambda m: (answer, "test model"))
    assert d["source"] == "rules" and "rejected twice" in d["note"]
    assert "GENERATED ALWAYS AS (unit_label)" in d["sql"]


def test_model_gone_or_talking_nonsense(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "did not answer" in post("/api/draft-repair").json()["note"]
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(200, text="<html>", request=httpx.Request("POST", "http://x")))
    assert "did not answer" in post("/api/draft-repair").json()["note"]
    monkeypatch.setattr(ai, "CALLS_PER_HOUR", 2)
    assert "hourly limit" in post("/api/draft-repair").json()["note"]


def test_two_visitors_do_not_share_anything():
    other = sample_files() | {"db/migration.up.sql": "ALTER TABLE feedback ADD COLUMN channel VARCHAR(20) NULL;"}
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda i: post("/api/advise", other if i % 2 else None).json(), range(16)))
    assert all(g == got[i % 2] for i, g in enumerate(got)) and got[0] != got[1]


def test_wrong_input_gets_a_sentence_not_a_crash():
    f = sample_files()
    cases = [
        (f | {"db/migration.up.sql": ""}, "db/migration.up.sql is empty"),
        (f | {"db/migration.up.sql": "ALTER TABLE nope ADD COLUMN a INT;"}, "line 1: MySQL error 1146"),
        (f | {"db/migration.up.sql": "ALTER TABLE"}, "db/migration.up.sql, line 1"),
        (f | {"db/schema.before.sql": "CREATE TABLE ("}, "db/schema.before.sql, line 1"),
        (f | {"settings.yaml": "hotfix_minutes: soon"}, "settings.yaml"),
        (f | {"settings.yaml": "- a"}, "settings.yaml"),
        (f | {"db/queries.previous.sql": "SELECT 1;" * 1501}, "The limit is 1500"),
        (f | {"db/queries.previous.sql": "SELECT " + "(" * 20000 + ";"}, None),
        (f | {"db/queries.previous.sql": "SELECT (SELECT " * 3000 + "1" + ")" * 3000}, "nested too deeply"),
        (f | {"passwd": "x"}, "No file named passwd"),
    ]
    for files, says in cases:
        r = post("/api/advise", files)
        if says is None:
            assert r.status_code == 200
        else:
            assert r.status_code == 422 and says in r.json()["detail"], (says, r.text[:300])
    assert post("/api/advise", f | {"flags.json": "x" * 700_000}).status_code == 413
    assert post("/api/rehearse", option="repair", steps=[{"id": "nope"}]).status_code == 422
    assert post("/api/rehearse", option="nope", steps=[]).status_code == 422


def test_odd_files_are_named_as_unreadable():
    bomb = "a: &a [x,x]\nb: &b [*a,*a]\nc: [*b,*b]"
    files = sample_files() | {"argocd/application.yaml": bomb, "flags.json": "[]", "mobile/calls.csv": "a,b\n1,2",
                              "ecr/images.json": "{}", "api/openapi.previous.yaml": "just text"}
    states = {c["path"]: c["state"] for c in post("/api/advise", files).json()["coverage"]}
    assert all(states[p] == "unreadable" for p in files if files[p] != sample_files()[p])


def test_a_large_release_answers_in_time():
    files = sample_files()
    files["db/schema.before.sql"] += "".join(f"CREATE TABLE t{i} (id INT NOT NULL, v INT);" for i in range(1200))
    files["db/queries.previous.sql"] += "".join(f"\nSELECT id, v FROM t{i} WHERE v = ?;" for i in range(1200))
    begun = time.monotonic()
    assert post("/api/advise", files).status_code == 200
    assert time.monotonic() - begun < 6


def test_command_line_stops_a_release_that_cannot_be_taken_back(tmp_path, capsys):
    shutil.copytree(SAMPLE, tmp_path / "r")
    assert main(str(tmp_path / "r")) == 0
    (tmp_path / "r/db/migration.up.sql").write_text("ALTER TABLE staff DROP COLUMN unit_name;")
    assert main(str(tmp_path / "r")) == 1
    assert "cannot be taken back" in capsys.readouterr().out


def test_a_migration_name_cannot_end_the_text_block_of_the_runbook():
    files = sample_files()
    files["db/migration.up.sql"] = files["db/migration.up.sql"].replace(
        "20261112_0142_feedback_channel.js", "x\nBY_HAND\ntouch owned\n")
    text = post("/api/runbook", files, option="repair", steps=plan(files=files)).text
    block = text[text.index("by_hand '7."):].split("\n")
    mark = block[0].split("<<'")[1].rstrip("'")
    assert "touch owned" in block[:block.index(mark)]


def test_input_that_is_too_long_is_answered_with_a_sentence():
    steps = [s | {"sql": "x" * 30_000} if s["id"] == "ddl" else s for s in plan()]
    r = post("/api/rehearse", option="repair", steps=steps)
    assert r.status_code == 422 and r.json()["detail"] == "The SQL of a step is longer than 20,000 characters."
    r = client.post("/api/advise", json={"files": "x"})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)
