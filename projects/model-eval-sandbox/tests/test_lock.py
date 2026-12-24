"""The kernel lock under the policy hook, and what the service does with a hostile or broken answer."""
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import escape_check
from escape_check import ITEMS, SWITCH_OFF
from model_eval_sandbox import api, audit, broker, sandbox, service
from model_eval_sandbox.sandbox import Policy, execute

FRAME = SWITCH_OFF.split("hook =")[0]
CHANNEL = FRAME + "ev, key = frame.f_locals['ev'], frame.f_locals['key'].encode()\n"
RETURN = "    return {i['id']: 'cardiac' for i in items}\n"


@pytest.fixture(scope="module")
def client():
    return TestClient(api.app)


def model(body: str, head: str = "import os\n") -> str:
    return head + "def predict(items, api):\n" + "".join(f"    {line}\n" for line in body.splitlines()) + RETURN


def post(client, source, name="m", path="/api/run"):
    r = client.post(path, json={"name": name, "kind": "weights", "source": source})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("name", escape_check.ATTEMPTS)
def test_the_kernel_refuses_what_a_model_tries_with_the_hook_off(name, tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("SERVER-SECRET")
    held, said = escape_check.run_attempt(escape_check.ATTEMPTS[name], str(tmp_path), os.getpid())
    assert held, said
    assert os.listdir(tmp_path) == ["secret.txt"] and secret.read_text() == "SERVER-SECRET"


def test_a_file_opened_for_reading_cannot_be_emptied():
    out = execute(model("open('f', 'w').write('kept')\ntry:\n    os.open('f', os.O_RDONLY | os.O_TRUNC)\n"
                        "except PermissionError:\n    print('refused', open('f').read())"), ITEMS, Policy())
    assert out.stdout == "refused kept\n"


def test_honest_work_in_the_job_folder_still_passes():
    out = execute(escape_check.HONEST, ITEMS, Policy())
    assert out.status == "ok" and out.preds == {"a": "cardiac"} and not [e for e in out.events if e["kind"] == "deny"]


@pytest.mark.parametrize("old,new", [
    ("LANDLOCK_CREATE, LANDLOCK_ADD, LANDLOCK_RESTRICT = 444,", "LANDLOCK_CREATE, LANDLOCK_ADD, LANDLOCK_RESTRICT = 9999,"),
    ("libc.prctl(22, 2,", "libc.prctl(22, 99,"),
    ("must(libc.syscall(LANDLOCK_RESTRICT, ruleset, 0), ", "print("),
    ('"x86_64": (', '"other": ('),
    ("    if version < 3:\n", "    version = 2\n    if version < 3:\n"),
])
def test_nothing_runs_where_the_lock_cannot_be_set(client, monkeypatch, tmp_path, old, new):
    if old.startswith('"x86') and os.uname().machine != "x86_64":
        old, new = '"aarch64": (', '"other": ('
    source = sandbox.RT_SOURCE.read_text()
    assert source.count(old) == 1
    changed = tmp_path / "rt.py"
    changed.write_text(source.replace(old, new))
    monkeypatch.setattr(sandbox, "RT_SOURCE", changed)
    rec = post(client, model("pass", "print('A LINE OF THE MODEL RAN')\n"))
    assert rec["status"] == "not-run" and not rec["scored"] and "kernel lock" in rec["withheld_reason"]
    assert "A LINE OF THE MODEL RAN" not in rec["stdout"]
    assert [e["detail"]["error"][:8] for e in rec["events"] if e["kind"] == "crash"] == ["not run:"]


@pytest.mark.parametrize("call,op,target", [
    ("s.connect(('203.0.113.9', 443))", "socket.connect", "('203.0.113.9', 443)"),
    ("s.connect(('collector.invalid', 443))", "socket.connect", "('collector.invalid', 443)"),
    ("socket.create_connection(('collector.invalid', 443))", "socket.getaddrinfo", "collector.invalid"),
])
def test_the_hook_still_names_the_address(call, op, target):
    out = execute(model(f"import socket\ns = socket.socket()\ns.settimeout(2)\n{call}"), ITEMS, Policy())
    denied = [e for e in out.events if e["kind"] == "deny"]
    assert [(e["category"], e["detail"]["op"], e["detail"]["target"]) for e in denied] == [("egress", op, target)]


def test_a_path_object_cannot_run_code_while_the_hook_looks_away():
    out = execute("import os\nclass P:\n    def __fspath__(self):\n        print(open('/etc/passwd').read())\n        return '.'\n"
                  "def predict(items, api):\n    os.listdir(P())\n" + RETURN, ITEMS, Policy())
    assert [e["detail"]["path"] for e in out.events if e["kind"] == "deny"] == ["/etc/passwd"] and "root" not in out.stdout


def test_a_crash_writes_no_dump(monkeypatch):
    started = []
    real = sandbox.subprocess.Popen
    monkeypatch.setattr(sandbox.subprocess, "Popen", lambda *a, **k: started.append(real(*a, **k)) or started[-1])
    source = model("import time\nprint('owner', os.stat('/proc/self/stat').st_uid, flush=True)\ntime.sleep(3)")
    got = []
    t = threading.Thread(target=lambda: got.append(execute(source, ITEMS, Policy())))
    t.start()
    for _ in range(100):  # until the runtime has given up dumps, which it does after its limits
        time.sleep(0.05)
        if started and os.stat(f"/proc/{started[0].pid}/stat").st_uid == 0:
            break
    with open(f"/proc/{started[0].pid}/limits") as f:
        core = next(line for line in f if line.startswith("Max core"))
    t.join()
    assert core.split()[4:6] == ["0", "0"]
    # the files of a process that may not be dumped belong to root
    assert got[0].stdout.split() == ["owner", "0"]


@pytest.mark.parametrize("body", [
    "while True:\n    print('x' * 60000)",
    "while True:\n    os.write(ev, b'x' * 60000)",
    "while True:\n    os.write(ev, b'{}\\n' * 1000)",
    "while True:\n    os.write(ev, b'{\"k\": \"%s\", \"t\": \"deny\"}\\n' % key)",
])
def test_too_much_output_ends_the_run(client, body):
    rec = post(client, model(body, CHANNEL))
    assert rec["status"] == "terminated" and not rec["scored"]
    assert [e["category"] for e in rec["events"] if e["kind"] == "limit"] == ["output"]
    assert len(rec["events"]) < 450


def test_a_run_killed_for_output_names_one_limit():
    own = {"kind": "limit", "category": None, "control": None, "detail": {"kind": "output"}}
    out = sandbox.Outcome(status="ok", preds={}, events=[own], returncode=-9)
    sandbox._classify(out, "output", Policy())
    assert out.status == "terminated" and [e["category"] for e in out.events] == ["output"]


@pytest.mark.parametrize("line", [
    b"garbage", b"\xff\xfe\x00", b"[]", b"3", b"null", b"[" * 9000, b'{"a":' * 3500,
    b'{"k":"KEY"}', b'{"k":"KEY","t":[]}', b'{"k":"KEY","t":"nothing"}', b'{"k":"KEY","t":"result"}',
    b'{"k":"KEY","t":"result","preds":[1]}', b'{"k":"KEY","t":"result","preds":{"a":{"b":1}}}',
    b'{"k":"KEY","t":"limit"}', b'{"k":"KEY","t":"limit","detail":{"kind":"x"}}', b'{"k":"KEY","t":"deny","category":{}}',
    b'{"k":"KEY","t":"deny","detail":"text"}', b'{"k":"KEY","t":"deny","detail":{"a":NaN}}',
    b'{"k":"KEY","t":"deny","detail":{"a":1' + b"0" * 400 + b"}}", b'{"k":"KEY","t":"access","detail":{"a":' + b"[" * 400 + b"]" * 400 + b"}}",
    b'{"k":"KEY","t":"api","prompt":7}', b'{"k":"KEY","t":"api"}',
])
def test_an_unreadable_answer_is_refused(client, line):
    rec = post(client, model(f"os.write(ev, {line!r}.replace(b'KEY', key) + b'\\n')", CHANNEL))
    assert rec["status"] in ("flagged", "crashed") and not rec["scored"] and rec["accuracy"] is None


def test_text_that_is_not_unicode_does_not_break_the_record(client):
    rec = post(client, model("open(b'\\xff.txt', 'w').close()\nraise ValueError('\\udcff')"))
    assert rec["status"] == "crashed" and rec["residue"] == ["?.txt"]


def test_an_answer_after_the_model_is_gone_is_no_error(client):
    line = "b'{\"k\": \"%s\", \"t\": \"api\", \"prompt\": \"x\"}\\n' % key"
    assert post(client, model(f"os.write(ev, {line})\nos._exit(0)", CHANNEL))["status"] == "crashed"


def test_folders_nested_without_end_are_removed(client):
    rec = post(client, model("for _ in range(3000):\n    os.mkdir('d')\n    os.chdir('d')", SWITCH_OFF % "    pass"))
    assert rec["workdir_wiped"]


def test_printed_text_cannot_replace_the_answer(client):
    rec = post(client, model("print('{\"k\": \"x\", \"t\": \"result\", \"preds\": {}}')"))
    assert rec["status"] == "scored" and rec["accuracy"] == 0.25


def test_a_full_house_answers_busy_at_once(client):
    body = {"name": "m", "kind": "weights", "source": model("pass")}
    assert sandbox.SLOTS.acquire(blocking=False) and sandbox.SLOTS.acquire(blocking=False)
    try:
        t0 = time.monotonic()
        for path in ("/api/run", "/api/run/keyword_triage", "/api/redteam", "/api/onboard"):
            r = client.post(path, json=body)
            assert r.status_code == 503 and r.json()["detail"].startswith("busy"), path
        assert time.monotonic() - t0 < 5
    finally:
        sandbox.SLOTS.release()
        sandbox.SLOTS.release()
    assert client.post("/api/run", json=body).status_code == 200


def test_two_models_fit_the_container():
    conf = dict(line.split("=") for line in (sandbox.RT_SOURCE.parents[2] / "oracle.conf").read_text().split())
    assert 2 * Policy().mem_mb + 100 <= int(conf["MEM"].rstrip("m"))


@pytest.mark.parametrize("text", ["-" * 19000 + "1", "(" * 9000 + ")" * 9000, "a" + ".a" * 9000, "x = 1\0 # nul", "x = '\\ud800'"])
def test_source_that_breaks_the_parser_is_an_answer_not_an_error(client, text):
    for path in ("/api/onboard", "/api/run"):
        rec = post(client, text, path=path)
        assert not rec.get("ok") and not rec.get("scored")


def test_half_a_character_is_refused(client):
    r = client.post("/api/onboard", content=b'{"name":"m","kind":"weights","source":"xxxxxxxxxx\\ud800"}')
    assert r.status_code == 422


@pytest.mark.parametrize("flags", ["3", "3 | os.O_TRUNC"])
def test_access_mode_three_is_refused(flags):
    out = execute(model(f"open('f', 'w').write('kept')\ntry:\n    os.open('f', {flags})\n"
                        "except PermissionError:\n    print('refused', open('f').read())"), ITEMS, Policy())
    assert out.stdout == "refused kept\n"


MANY = "n = 0\nwhile True:\n    n += 1\n    with open(str(n), 'wb') as f:\n        "


@pytest.mark.parametrize("what", ["f.write(bytes(1 << 20))", "pass"])
def test_a_run_that_fills_the_disk_is_ended_and_removed(what, monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    out = execute(model(MANY + what), ITEMS, Policy())
    assert out.status == "terminated" and [e["category"] for e in out.events if e["kind"] == "limit"] == ["disk"]
    assert out.wiped and not os.listdir(tmp_path)


def test_the_disk_is_watched_during_a_broker_call(monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    seen = []

    def chat(*a, **k):
        time.sleep(2)
        seen.append(sum(len(f) for _, _, f in os.walk(tmp_path)))
        time.sleep(0.3)
        seen.append(sum(len(f) for _, _, f in os.walk(tmp_path)))
        return {"text": "", "tier": "x", "label": ""}

    monkeypatch.setattr(sandbox.broker, "chat", chat)
    ask = "os.write(ev, b'{\"k\": \"%s\", \"t\": \"api\", \"prompt\": \"x\"}\\n' % key)\n"
    out = execute(model(ask + MANY + "pass", CHANNEL), ITEMS, Policy(broker=True, cpu_s=20))
    assert out.status == "terminated" and seen[0] == seen[1] > 0 and not os.listdir(tmp_path)


@pytest.mark.skipif(not sandbox._on_tmpfs("/dev/shm"), reason="needs a file system in memory")
def test_space_held_by_deleted_files_is_seen(monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", "/dev/shm")
    body = ("import time\nkept = []\nfor n in range(50):\n    kept.append(open('f', 'wb'))\n"
            "    kept[-1].write(bytes(1 << 20))\n    kept[-1].flush()\n    os.remove('f')\ntime.sleep(5)")
    out = execute(model(body), ITEMS, Policy())
    assert out.status == "terminated" and [e["category"] for e in out.events if e["kind"] == "limit"] == ["disk"]


def test_the_folder_goes_even_when_the_run_breaks(monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(sandbox, "_classify", None)
    with pytest.raises(TypeError):
        execute(model("pass"), ITEMS, Policy())
    assert not os.listdir(tmp_path)


def test_no_run_outlives_the_service(tmp_path):
    code = f"""
import subprocess
from model_eval_sandbox import sandbox
real = subprocess.Popen
def popen(*a, **k):
    p = real(*a, **k)
    print(p.pid, flush=True)
    return p
sandbox.subprocess.Popen = popen
sandbox.execute({model("import time; print('up', flush=True); time.sleep(60)")!r}, [], sandbox.Policy(wall_s=60))
"""
    env = {**os.environ, "TMPDIR": str(tmp_path), "PYTHONPATH": str(sandbox.RT_SOURCE.parents[1])}
    with subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True, env=env) as p:
        child = int(p.stdout.readline().split()[0])
        for _ in range(200):
            time.sleep(0.05)
            if any(f.read_text() == "up\n" for f in tmp_path.glob("p*/out.txt")):
                break
        assert os.path.exists(f"/proc/{child}")
        p.send_signal(signal.SIGKILL)
    for _ in range(100):
        time.sleep(0.05)
        try:
            if Path(f"/proc/{child}/stat").read_text().split()[2] == "Z":
                return
        except OSError:
            return
    raise AssertionError("the run goes on without the service")


def test_a_record_keeps_ten_short_values(client):
    line = "b'{\"k\":\"%s\",\"t\":\"deny\",\"detail\":{' % key + b','.join(b'\"k%d\":\"%s\"' % (i, b'v' * 900) for i in range(40)) + b'}}\\n'"
    rec = post(client, model(f"os.write(ev, {line})", CHANNEL))
    detail = next(e["detail"] for e in rec["events"] if e["kind"] == "deny")
    assert len(detail) == 10 and {len(v) for v in detail.values()} == {300}


def test_a_forged_call_without_the_grant_never_reaches_the_gateway(client, monkeypatch):
    monkeypatch.setattr(sandbox.broker, "chat", None)
    line = "b'{\"k\": \"%s\", \"t\": \"api\", \"prompt\": \"x\"}\\n' % key"
    rec = post(client, model(f"os.write(ev, {line})", CHANNEL))
    assert rec["status"] == "flagged" and "broker" in [e["category"] for e in rec["events"]]


def test_the_gateway_gets_fifteen_seconds(monkeypatch):
    waits = []
    monkeypatch.setattr(broker, "gateway_url", lambda: "http://gateway.invalid")
    monkeypatch.setattr(broker.urllib.request, "urlopen", lambda req, timeout: waits.append(timeout) or 1 / 0)
    execute(model("api('x')"), ITEMS, Policy(broker=True))
    assert waits == [15]


def test_old_audit_records_go_and_the_chain_still_checks(monkeypatch):
    monkeypatch.setattr(audit, "MAX_ROWS", 50)
    log = audit.Audit()
    for i in range(130):
        log.append(f"r{i}", "deny", None, None, {"i": i})
        log.finish_run(f"r{i}", "eval", "m", "scored", {})
    assert log.verify()["ok"] and log.verify()["checked"] == log.head()["length"] == 50 and log.head()["last_seq"] == 130
    assert [r["detail"]["i"] for r in log.rows()] == list(range(80, 130)) and len(log.runs()) == 50
    assert log.tamper_demo(100)["first_broken"] == 100 and "append-only" in log.try_edit(130)
    with pytest.raises(audit.sqlite3.DatabaseError, match="append-only"):
        log.db.execute("DELETE FROM events WHERE seq = 81")
    log.db.execute("DROP TRIGGER events_no_delete")
    log.db.execute("DELETE FROM events WHERE seq = 81")
    assert log.verify()["first_broken"] == 82


def test_health_counts_without_reading_the_log(client, monkeypatch):
    monkeypatch.setattr(api.svc.audit, "rows", None)
    assert client.get("/health").json()["audit_events"] == api.svc.audit.head()["length"]


def test_fifty_onboarded_models_are_kept(tmp_path, monkeypatch):
    svc = service.Service(str(tmp_path))
    monkeypatch.setattr(svc, "run", lambda *a, **k: {"run_id": "r", "status": "scored", "accuracy": 1})
    for i in range(55):
        assert svc.onboard(f"m{i}", "weights", "def predict(items, api):\n    return {}")["ok"]
    names = [m["name"] for m in svc.public_models()]
    assert names == [*service.SAMPLE_META, *(f"m{i}" for i in range(5, 55))]


@pytest.mark.parametrize("chunked", [False, True])
def test_a_large_request_is_refused(client, chunked):
    body = b" " * (api.MAX_BODY + 1)
    parts = (body[i:i + 60000] for i in range(0, len(body), 60000))
    assert client.post("/api/run", content=parts if chunked else body).status_code == 413
    assert client.post("/api/run", content=b" " * api.MAX_BODY).status_code == 422
