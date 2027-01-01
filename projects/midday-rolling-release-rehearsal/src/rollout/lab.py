"""One rehearsal: build the fleet a visitor left, send traffic, run Ansible, report what happened."""

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from .balancer import SLOW_MS, Balancer
from .monitoring import Prometheus

HERE = Path(__file__).parent
PLAYS = HERE / "ansible"
sys.path.insert(0, str(PLAYS / "module_utils"))
import fleet

HOSTS = [f"web{n}" for n in range(1, 9)]
OLD, NEW = "2.3", "2.4"
MINIMUM = 4
LEAST = 80
WARMUP = 3
AFTER = 6
TIME_LIMIT = 420
WITHOUT_THE_SETTING = ("web5", "web6")

FAULTS = {
    "none": "Nothing is wrong",
    "crash": "It crashes at start",
    "orders": "1 order in 4 fails, server says it is fine",
    "leak": "Memory slowly grows",
    "config": "A setting is missing on 2 servers",
}


def new_fleet():
    return {h: {"release": {"version": OLD, "fault": "none"}, "serving": True} for h in HOSTS}


def consistent(state):
    releases = {json.dumps(s["release"], sort_keys=True) for s in state.values()}
    return len(releases) == 1 and all(s["serving"] for s in state.values())


def free_ports(count):
    sockets = [socket.socket() for _ in range(count)]
    for s in sockets:
        s.bind(("127.0.0.1", 0))
    ports = [s.getsockname()[1] for s in sockets]
    for s in sockets:
        s.close()
    return ports


class Run:
    """`settings`: fault, batch, drain, watch, limit, minimum. `state` is changed to what the run leaves behind."""

    def __init__(self, settings, state, break_after=None):
        self.settings = settings
        self.state = state
        self.break_after = break_after
        self.stage = "Starting eight servers, the balancer and Prometheus"
        self.result = None
        self.balancer = None
        self.events_file = None
        self.serving_low = len(HOSTS)
        self._children = []

    # What the page polls while the run is going.
    def progress(self):
        balancer = self.balancer
        if not balancer:
            return {"stage": self.stage, "boxes": boxes(self.state), "series": []}
        now = {}
        for host in HOSTS:
            version = self.versions.get(host, OLD)
            now[host] = {"release": {"version": version}, "serving": host in balancer.rotation}
        return {"stage": self.stage, "boxes": boxes(now), "series": series(list(balancer.log))}

    def execute(self):
        work = Path(tempfile.mkdtemp(prefix="rollout-"))
        prometheus = None
        try:
            ports = free_ports(len(HOSTS) + 1)
            self.ports = dict(zip(HOSTS, ports[:-1]))
            self.roots = {h: work / "hosts" / h for h in HOSTS}
            self.versions = {h: self.state[h]["release"]["version"] for h in HOSTS}
            target = {"version": NEW, "fault": self.settings["fault"]}
            self._lay_out(work, target)
            balancer = Balancer(self.ports)
            balancer.start()
            lb = f"http://127.0.0.1:{balancer.admin_port}"
            prometheus = Prometheus(work, ports[-1], balancer.admin_port, self.ports.values(), NEW, OLD,
                                    self.settings["limit"])
            for host in HOSTS:
                self._children.append(fleet.start(self.roots[host], self.ports[host], host, HERE / "server_process.py"))
            # A server a broken run left out of service may not start at all, so only serving ones are awaited.
            for host in HOSTS:
                if self.state[host]["serving"]:
                    wait_port(self.ports[host])
                    balancer.put_in(host, self.versions[host])
            prometheus.wait_ready()
            self.balancer = balancer
            balancer.traffic(True)
            self.stage = f"Measuring {WARMUP} s of normal traffic"
            time.sleep(WARMUP)
            self.result = self._play(work, lb, prometheus, target)
        finally:
            self._close(work, prometheus)
        return self.result

    def _lay_out(self, work, target):
        (work / "releases").mkdir()
        for name, release in (("old", {"version": OLD, "fault": "none"}), ("new", target)):
            (work / "releases" / f"{name}.json").write_text(json.dumps(release))
        inventory = ["[fleet]"]
        for host in HOSTS:
            root = self.roots[host]
            root.mkdir(parents=True)
            (root / "release.json").write_text(json.dumps(self.state[host]["release"]))
            config = "SHOP_REGION=eu\n"
            if not (self.settings["fault"] == "config" and host in WITHOUT_THE_SETTING):
                config += "PAYMENT_URL=http://payments.internal\n"
            (root / "config.env").write_text(config)
            inventory.append(f"{host} port={self.ports[host]} root={root}")
        inventory += ["", "[fleet:vars]", "ansible_connection=local", f"ansible_python_interpreter={sys.executable}"]
        (work / "inventory.ini").write_text("\n".join(inventory) + "\n")
        (work / "ansible.cfg").write_text("[defaults]\n")

    def _ansible(self, work, playbook, variables, limit_at):
        env = {
            **os.environ,
            "ANSIBLE_CONFIG": str(work / "ansible.cfg"), "ANSIBLE_HOME": str(work / "ansible-home"),
            "ANSIBLE_LOCAL_TEMP": str(work / "tmp"), "ANSIBLE_REMOTE_TEMP": str(work / "tmp"),
            "ANSIBLE_LIBRARY": str(PLAYS / "library"), "ANSIBLE_MODULE_UTILS": str(PLAYS / "module_utils"),
            "ANSIBLE_CALLBACK_PLUGINS": str(PLAYS / "callback_plugins"), "ANSIBLE_CALLBACKS_ENABLED": "events",
            "ANSIBLE_PIPELINING": "true", "ANSIBLE_FORKS": "2", "ANSIBLE_RETRY_FILES_ENABLED": "false",
            "ANSIBLE_DEPRECATION_WARNINGS": "false", "ROLLOUT_EVENTS": str(self.events_file),
        }
        command = [sys.executable, "-m", "ansible", "playbook", "-i", str(work / "inventory.ini"),
                   str(PLAYS / playbook), "-e", json.dumps(variables)]
        with open(work / "ansible.log", "ab") as log:
            process = subprocess.Popen(command, stdout=log, stderr=log, stdin=subprocess.DEVNULL, env=env,
                                       start_new_session=True)
        seen = 0
        while process.poll() is None:
            events = read_events(self.events_file)
            for event in events[seen:]:
                self._follow(event)
                if self.break_after and event["event"] == "result" and event["task"] == self.break_after:
                    self.break_after = None
                    os.killpg(process.pid, signal.SIGKILL)
            seen = len(events)
            if time.monotonic() > limit_at:
                os.killpg(process.pid, signal.SIGKILL)
            time.sleep(0.1)
        process.wait()
        return process.returncode

    def _follow(self, event):
        if event["event"] == "task":
            self.stage = event["task"]
        elif event["task"].endswith("Start the server"):
            self.versions[event["host"]] = NEW if self.playing == "rollout.yml" else OLD

    def _play(self, work, lb, prometheus, target):
        balancer = self.balancer
        settings = self.settings
        limit_at = time.monotonic() + TIME_LIMIT
        variables = {
            "lb": lb, "prometheus": prometheus.url, "server_script": str(HERE / "server_process.py"),
            "old_file": str(work / "releases/old.json"), "new_file": str(work / "releases/new.json"),
            "old_version": OLD, "new_version": NEW, "batch": settings["batch"], "drain": settings["drain"],
            "watch": settings["watch"], "minimum": settings["minimum"], "least": LEAST,
        }
        repaired = 0
        # A run that was broken off leaves a mixed fleet: put it back before starting over.
        if not consistent(self.state):
            self.playing = "rollback.yml"
            self.events_file = work / "repair.jsonl"
            self._ansible(work, "rollback.yml", variables, limit_at)
            repaired = len(changed_hosts(read_events(self.events_file)))
        self.playing = "rollout.yml"
        self.events_file = work / "rollout.jsonl"
        code = self._ansible(work, "rollout.yml", variables, limit_at)
        events = read_events(self.events_file)
        changed = changed_hosts(events)
        failure = next((e for e in events if e["event"] == "result" and e["status"] == "failed"), None)
        timed_out = time.monotonic() > limit_at
        broken_off = code < 0 and not timed_out
        gates = [e["gate"] for e in events if e["event"] == "result" and e["gate"]]
        after = []
        rolled_back = []
        # Read now: the rollback restarts the server and writes after this line.
        server_line = ""
        if failure and failure["task"].endswith("Check health"):
            lines = (self.roots[failure["host"]] / "server.log").read_text().strip().splitlines()
            server_line = f"{failure['host']} server.log: {lines[-1]}" if lines else ""
        if code == 0 and changed:
            self.stage = f"Watching the whole fleet for {AFTER} s more"
            time.sleep(AFTER)
            after = sorted({r["metric"]["alertname"] for r in prometheus.query('ALERTS{alertstate="firing"}')})
        elif code != 0 and not broken_off:
            self.playing = "rollback.yml"
            self.events_file = work / "rollback.jsonl"
            self.stage = "Rolling back"
            self._ansible(work, "rollback.yml", variables, time.monotonic() + TIME_LIMIT)
            rolled_back = changed_hosts(read_events(self.events_file))

        self.stage = "Counting"
        balancer.traffic(False)
        end = time.monotonic() + 8
        while balancer.open_requests and time.monotonic() < end:
            time.sleep(0.05)
        log = list(balancer.log)
        failed = sum(e["status"] >= 500 for e in log)
        time.sleep(1.2)
        counted = {
            "requests": prometheus.total("sum(last_over_time(lb_requests_total[10s]))"),
            "failed": prometheus.total('sum(last_over_time(lb_requests_total{outcome="failed"}[10s])) or vector(0)'),
        }
        self.serving_low = min(n for _, n in balancer.samples)
        result = {
            "settings": settings, "requests": len(log), "failed": failed, "prometheus": counted,
            "batches": -(-len(HOSTS) // settings["batch"]), "changed": len(changed), "rolled_back": len(rolled_back),
            "repaired": repaired, "after_alerts": after, "serving_low": self.serving_low,
            "series": series(log), "gates": gates, "log_line": server_line or log_line(log),
            "failure": None, "broken_off": broken_off,
            "unserved": sum(e["server"] == "none" for e in log),
            "new_errors": sum(e["status"] >= 500 and e["version"] == NEW and e["note"] != "connection lost" for e in log),
        }
        if failure or (code != 0 and not broken_off):
            host = failure["host"] if failure else HOSTS[0]
            gate = failure["gate"] if failure else {}
            result["failure"] = {
                "batch": HOSTS.index(host) // settings["batch"] + 1,
                "task": failure["task"] if failure else "",
                "kind": "time" if timed_out else gate.get("verdict") or (
                    "health" if failure and failure["task"].endswith("Check health") else "task"),
                "alerts": gate.get("alerts", []), "message": failure["msg"] if failure else "",
            }
        return result

    def _close(self, work, prometheus):
        if self.balancer:
            self.balancer.traffic(False)
            for host in HOSTS:
                release = (self.roots[host] / "release.json").read_text()
                running = fleet.running_release(self.roots[host]) == release
                self.state[host] = {"release": json.loads(release),
                                    "serving": running and host in self.balancer.rotation}
            self.balancer.close()
        if prometheus:
            prometheus.close()
        for host in getattr(self, "roots", {}).values():
            fleet.stop(host)
        for child in self._children:
            child.wait(5)
        self.log_tail = (work / "ansible.log").read_text()[-3000:] if (work / "ansible.log").exists() else ""
        shutil.rmtree(work, ignore_errors=True)


def wait_port(port, seconds=10):
    end = time.monotonic() + seconds
    while True:
        try:
            socket.create_connection(("127.0.0.1", port), 1).close()
            return
        except OSError:
            if time.monotonic() > end:
                raise
            time.sleep(0.05)


def read_events(path):
    try:
        text = path.read_text()
    except OSError:
        return []
    return [json.loads(line) for line in text[: text.rfind("\n") + 1].splitlines()]


def changed_hosts(events):
    """Servers that were started afresh, whatever else the playbook reported as changed."""
    return sorted({e["host"] for e in events
                   if e["event"] == "result" and e["changed"] and e["task"].endswith("Start the server")})


def boxes(state):
    return [{"name": h, "version": state[h]["release"]["version"], "serving": state[h]["serving"]} for h in HOSTS]


def series(log):
    """Per second: requests, failed, and answered orders that took longer than SLOW_MS."""
    rows = {}
    for entry in log:
        row = rows.setdefault(int(entry["t"]), [0, 0, 0])
        row[0] += 1
        row[1] += entry["status"] >= 500
        row[2] += entry["status"] < 500 and entry["kind"] == "order" and entry["ms"] > SLOW_MS
    first = min(rows, default=0)
    return [rows.get(s, [0, 0, 0]) for s in range(first, max(rows, default=-1) + 1)]


def log_line(log):
    bad = [e for e in log if e["status"] >= 500]
    if not bad:
        return ""
    # A failure of the new version says more than a connection cut by a short drain.
    entry = next((e for e in bad if e["version"] == NEW and e["note"] != "connection lost"), bad[0])
    method = "GET /report" if entry["kind"] == "report" else "POST /order"
    version = "" if entry["version"] == "none" else f" (release {entry['version']})"
    server = "balancer" if entry["server"] == "none" else entry["server"]
    return f"{entry['t']:.2f}s {server}{version} {method} -> {entry['status']} in {entry['ms']} ms: {entry['note']}"


LOCK = threading.Lock()
