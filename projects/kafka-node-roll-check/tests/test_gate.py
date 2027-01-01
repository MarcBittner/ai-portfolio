"""gate.sh against a stand-in cluster: small kubectl and kafka-topics.sh scripts that share one state file."""
import json
import os
import signal
import stat
import subprocess
import sys
from pathlib import Path

import pytest

GATE = Path(__file__).parents[1] / "src/noderoll/gate.sh"

COMMON = f"""#!{sys.executable}
import fcntl, json, os, re, sys, time
path = os.environ["STATE"]
def state(change=None):
    with open(path, "r+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        s = json.load(f)
        if change:
            out = change(s)
            f.seek(0); f.truncate(); json.dump(s, f); f.flush()
            return out
        return s
def allowed(s):
    low, high = s["spec"]["minAvailable"], s["spec"]["maxUnavailable"]
    keep = 3 - high if low is None else low if isinstance(low, int) else -(-int(low[:-1]) * 3 // 100)
    return max(0, s["healthy"] - keep)
"""
KUBECTL = COMMON + """
if "patch" in sys.argv:
    def change(s):
        s["spec"].update(json.loads(sys.argv[-1])["spec"]); s["log"].append(dict(s["spec"]))
    state(change)
else:
    s = state()
    for k, v in {".status.currentHealthy": s["healthy"], ".status.expectedPods": 3, ".metadata.generation": 1,
                 ".status.observedGeneration": 1, ".status.disruptionsAllowed": allowed(s),
                 ".spec.minAvailable": s["spec"]["minAvailable"], ".spec.maxUnavailable": s["spec"]["maxUnavailable"]}.items():
        sys.argv[-1] = sys.argv[-1].replace("{" + k + "}", "" if v is None else str(v))
    print(sys.argv[-1].removeprefix("jsonpath="), end="")
"""
TOPICS = COMMON + """
s = state()
if s["topics_fail"]:
    sys.exit("Connection to node -1 could not be established")
if s["lag"] or s["healthy"] < 3:
    print("Topic: events Partition: 0 Leader: 1 Replicas: 0,1,2 Isr: 1,2")
"""
# The node group update: takes three brokers, each as soon as the budget allows, and notes what it saw.
UPDATE = COMMON + """
for _ in range(int(sys.argv[1])):
    def take(s):
        if not allowed(s):
            return False
        s["evicted_while"].append([s["healthy"], s["lag"]]); s["healthy"] -= 1
        return True
    while not state(take):
        time.sleep(0.01)
    time.sleep(0.3)
    state(lambda s: s.update(healthy=3, lag=True))    # Ready again, and still catching up
    time.sleep(0.01)
    if os.fork() == 0:
        time.sleep(0.4); state(lambda s: s.update(lag=False)); os._exit(0)
sys.exit(int(sys.argv[2]))
"""


@pytest.fixture
def lab(tmp_path):
    for name, text in {"kubectl": KUBECTL, "kafka-topics.sh": TOPICS, "update": UPDATE}.items():
        (tmp_path / name).write_text(text)
        (tmp_path / name).chmod((tmp_path / name).stat().st_mode | stat.S_IXUSR)
    path = tmp_path / "state.json"

    def run(*args, timeout=30, **change):
        path.write_text(json.dumps({"healthy": 3, "lag": False, "topics_fail": False, "evicted_while": [], "log": [],
                                    "spec": {"minAvailable": None, "maxUnavailable": 1}, **change}))
        env = {"PATH": f"{tmp_path}:{os.environ['PATH']}", "STATE": str(path), "BOOTSTRAP": "b:9092", "POLL": "0.05"}
        p = subprocess.Popen(["bash", GATE, *args], env=env, stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            code = p.wait(timeout)
        except subprocess.TimeoutExpired:
            code = None
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
        return code, json.loads(path.read_text())
    return run


def test_each_broker_leaves_only_when_the_last_one_is_back_in_sync(lab):
    code, s = lab("hold", "--", "update", "3", "0")
    assert code == 0
    assert s["evicted_while"] == [[3, False]] * 3
    assert s["spec"] == {"minAvailable": None, "maxUnavailable": 1}


def test_without_the_gate_the_second_broker_leaves_while_the_first_is_behind(lab, tmp_path):
    state = {"healthy": 3, "lag": False, "topics_fail": False, "evicted_while": [], "log": [],
             "spec": {"minAvailable": None, "maxUnavailable": 1}}
    (tmp_path / "state.json").write_text(json.dumps(state))
    subprocess.run([tmp_path / "update", "2", "0"], env={**os.environ, "STATE": str(tmp_path / "state.json")}, check=True)
    assert json.loads((tmp_path / "state.json").read_text())["evicted_while"] == [[3, False], [3, True]]


def test_no_answer_from_kafka_keeps_the_gate_closed(lab):
    code, s = lab("hold", "--", "update", "1", "0", timeout=2, topics_fail=True)
    assert code is None
    assert s["evicted_while"] == []
    assert s["spec"]["minAvailable"] == 3


def test_a_failed_update_is_reported_and_a_percentage_budget_is_restored(lab):
    code, s = lab("hold", "--", "update", "1", "7", spec={"minAvailable": "60%", "maxUnavailable": None})
    assert code == 7
    assert s["spec"] == {"minAvailable": "60%", "maxUnavailable": None}


def test_wait_returns_only_in_sync(lab):
    assert lab("wait")[0] == 0
    assert lab("wait", timeout=1, lag=True)[0] is None


def test_usage_errors_change_nothing(lab):
    for args in ((), ("hold",), ("open",)):
        code, s = lab(*args)
        assert code == 2 and s["log"] == []
