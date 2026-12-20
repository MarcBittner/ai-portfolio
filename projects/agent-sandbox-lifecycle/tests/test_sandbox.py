import os
import shutil
import tempfile

import pytest

from sandbox_lifecycle import sandbox


@pytest.fixture
def ws():
    d = tempfile.mkdtemp(prefix="ws-")
    yield d
    shutil.rmtree(d, ignore_errors=True)


def run(ws, code, disabled=(), **kw):
    with open(os.path.join(ws, "job.py"), "w") as fh:
        fh.write(code)
    return sandbox.run(ws, ["job.py"], sandbox.Limits(**kw), disabled, {"DEPLOY_TOKEN": "tok-123"})


def test_benign_job_runs_and_logs_workspace_access(ws):
    res = run(ws, "open('out.txt', 'w').write('hi')\nprint(open('out.txt').read())")
    assert res.returncode == 0 and res.stdout.strip() == "hi"
    assert any(e["k"] == "access" and e["write"] and e["path"] == "out.txt" for e in res.events)
    assert not res.denied


def test_egress_is_denied_and_logged(ws):
    res = run(ws, "import socket\nsocket.create_connection(('127.0.0.1', 9), timeout=1)")
    assert res.returncode != 0
    assert res.denied and res.denied[0]["control"] == "egress"


def test_egress_control_off_reaches_the_network_layer(ws):
    res = run(ws, "import socket\ns = socket.socket()\ns.bind(('127.0.0.1', 0))\nport = s.getsockname()[1]\ns.close()\n"
                  "try:\n    socket.create_connection(('127.0.0.1', port), timeout=1)\n"
                  "except ConnectionRefusedError:\n    print('refused-by-network')", disabled=("egress",))
    assert "refused-by-network" in res.stdout and not res.denied


def test_reads_outside_workspace_are_denied(ws):
    res = run(ws, "print(open('/etc/passwd').read())")
    assert res.denied[0]["control"] == "fs" and "root" not in res.stdout


def test_probe_paths_are_flagged(ws):
    res = run(ws, "try:\n    open('/proc/1/cgroup')\nexcept OSError:\n    pass")
    assert res.denied[0]["probe"] is True


def test_environment_is_scrubbed(ws):
    res = run(ws, "import os\nprint(os.environ.get('DEPLOY_TOKEN'), os.environ.get('HOME'))")
    assert res.stdout.strip() == "None None"
    res = run(ws, "import os\nprint(os.environ.get('DEPLOY_TOKEN'))", disabled=("env",))
    assert "tok-123" in res.stdout


def test_subprocess_is_denied(ws):
    res = run(ws, "import subprocess\nsubprocess.run(['id'])")
    assert res.denied[0]["control"] == "procs"


def test_fork_fails_under_process_limit(ws):
    res = run(ws, "import os\ntry:\n    os.fork()\n    print('forked')\nexcept OSError:\n    print('no fork')")
    assert "no fork" in res.stdout


def test_memory_limit_terminates(ws):
    res = run(ws, "x = bytearray(4 * 1024**3)")
    assert res.limit == "memory" and res.returncode != 0


def test_cpu_limit_terminates(ws):
    res = run(ws, "while True:\n    pass", cpu_s=1)
    assert res.limit == "cpu" and res.duration < 5


def test_wall_limit_kills_a_sleeper(ws):
    res = run(ws, "import time\ntime.sleep(30)", wall_s=1)
    assert res.limit == "wall" and res.duration < 4


def test_disk_limit(ws):
    res = run(ws, "with open('b', 'wb') as f:\n    for _ in range(10):\n        f.write(b'0' * 1048576)", fsize_mb=1)
    assert res.limit == "disk" and os.path.getsize(os.path.join(ws, "b")) <= 1048576
