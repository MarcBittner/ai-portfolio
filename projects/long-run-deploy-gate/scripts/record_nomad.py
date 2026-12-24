"""Record how a real Nomad server behaves, for the tests and the evidence panel.

    python scripts/record_nomad.py /path/to/nomad     (Linux, root, Docker, about one minute)

Starts a throwaway single-node agent, asks it to plan each edit in CASES against a running
job, then stops real processes and measures how long they were given. Needs no other package.
"""

import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "src/longrun/nomad_record.json"
API = "http://127.0.0.1:4646/v1"

AGENT = """
data_dir = "%(dir)s/data"
bind_addr = "127.0.0.1"
datacenter = "shop"
advertise {
  http = "127.0.0.1"
  rpc  = "127.0.0.1"
  serf = "127.0.0.1"
}
server {
  enabled          = true
  bootstrap_expect = 1
}
client {
  enabled           = true
  servers           = ["127.0.0.1"]
  options           = { "fingerprint.denylist" = "env_aws,env_gce,env_azure,env_digitalocean" }
  cpu_total_compute = 32000
  memory_total_mb   = 12000
  max_kill_timeout  = "%(max)s"
  meta { site = "onprem" }
}
plugin "raw_exec" {
  config { enabled = true }
}
plugin "docker" {
  config {
    volumes { enabled = true }
  }
}
"""

BASE = """
job "plan-base" {
  datacenters = ["shop"]
  type        = "service"
  priority    = 50
  meta { owner = "sim" }
  update {
    max_parallel     = 1
    min_healthy_time = "1s"
    health_check     = "task_states"
  }
  group "solve" {
    count = 2
    meta { line = "a" }
    restart {
      attempts = 0
      mode     = "fail"
    }
    ephemeral_disk { size = 300 }
    network {
      port "http" {}
    }
    service {
      name     = "solver"
      provider = "nomad"
      port     = "http"
      tags     = ["v1"]
    }
    task "solver" {
      driver       = "raw_exec"
      kill_timeout = "1s"
      config {
        command = "/bin/sleep"
        args    = ["3600"]
      }
      env { THREADS = "8" }
      meta { solver = "7" }
      template {
        data        = "mesh=fine"
        destination = "local/solver.conf"
      }
      logs {
        max_files     = 3
        max_file_size = 5
      }
      resources {
        cpu    = 100
        memory = 64
      }
    }
  }
}
"""

TASK = 'kill_timeout = "1s"'
GROUP = "count = 2"
CASES = [
    ("Nothing changed", "", ""),
    ("Task arguments (an image tag is the same field)", '["3600"]', '["3601"]'),
    ("Environment variable", 'THREADS = "8"', 'THREADS = "16"'),
    ("Task meta", 'solver = "7"', 'solver = "8"'),
    ("Group meta", 'line = "a"', 'line = "b"'),
    ("Job meta", 'owner = "sim"', 'owner = "cam"'),
    ("CPU", "cpu    = 100", "cpu    = 120"),
    ("Memory", "memory = 64", "memory = 80"),
    ("memory_max added", "memory = 64", "memory = 64\n        memory_max = 90"),
    ("Template content", "mesh=fine", "mesh=coarse"),
    ("Template change_mode", 'destination = "local/solver.conf"',
     'destination = "local/solver.conf"\n        change_mode = "noop"'),
    ("Log rotation", "max_files     = 3", "max_files     = 4"),
    ("Artifact added", TASK, TASK + '\n      artifact { source = "http://127.0.0.1/x.tgz" }'),
    ("Task user", TASK, TASK + '\n      user = "nobody"'),
    ("Driver", 'driver       = "raw_exec"', 'driver       = "exec"'),
    ("kill_timeout", TASK, 'kill_timeout = "3s"'),
    ("kill_signal", TASK, TASK + '\n      kill_signal = "SIGTERM"'),
    ("shutdown_delay", TASK, TASK + '\n      shutdown_delay = "2s"'),
    ("Task leader", TASK, TASK + "\n      leader = true"),
    ("Restart policy", "attempts = 0", "attempts = 1"),
    ("Update strategy", "max_parallel     = 1", "max_parallel     = 2"),
    ("Priority", "priority    = 50", "priority    = 60"),
    ("Service tag", '["v1"]', '["v2"]'),
    ("Service name", '"solver"\n      provider', '"solver-b"\n      provider'),
    ("Ephemeral disk size", "size = 300", "size = 320"),
    ("Network port added", 'port "http" {}', 'port "http" {}\n      port "metrics" {}'),
    ("Constraint the node meets", GROUP,
     GROUP + '\n    constraint {\n      attribute = "${meta.site}"\n      value     = "onprem"\n    }'),
    ("Constraint the node does not meet", GROUP,
     GROUP + '\n    constraint {\n      attribute = "${meta.site}"\n      value     = "cloud"\n    }'),
    ("Affinity added", GROUP,
     GROUP + '\n    affinity {\n      attribute = "${meta.site}"\n      value     = "onprem"\n    }'),
    ("Spread added", GROUP, GROUP + '\n    spread { attribute = "${node.datacenter}" }'),
    ("Datacenter added", '["shop"]', '["shop", "cloud"]'),
    ("Datacenter of the node removed", '["shop"]', '["cloud"]'),
    ("GPU asked for", "memory = 64", 'memory = 64\n        device "nvidia/gpu" {}'),
    ("Count up", GROUP, "count = 3"),
    ("Count down", GROUP, "count = 1"),
    ("Count down and a new environment variable", None, None),
    ("Reschedule policy", GROUP, GROUP + "\n    reschedule {\n      delay = \"45s\"\n    }"),
    ("Migrate policy", GROUP, GROUP + "\n    migrate { max_parallel = 2 }"),
    ("Disconnect policy", GROUP, GROUP + '\n    disconnect { lost_after = "6h" }'),
    ("Scaling policy", GROUP, GROUP + "\n    scaling {\n      min = 1\n      max = 4\n    }"),
    ("Service check added", 'tags     = ["v1"]',
     'tags     = ["v1"]\n      check {\n        type     = "tcp"\n        interval = "10s"\n        timeout  = "2s"\n      }'),
    ("CPU cores reserved", "cpu    = 100", "cores  = 1"),
    ("Workload identity", TASK, TASK + "\n      identity { env = true }"),
    ("Second task in the group", 'task "solver" {',
     'task "side" {\n      driver = "raw_exec"\n      config { command = "/bin/true" }\n    }\n    task "solver" {'),
    ("Group renamed", 'group "solve"', 'group "solve-b"'),
    ("Canary with a new environment variable", None, None),
]


def call(method, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(API + path, method=method, data=data)
    try:
        with urllib.request.urlopen(request, timeout=10) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"{method} {path}: {error.read().decode()}") from error


def parse(hcl):
    return call("POST", "/jobs/parse", {"JobHCL": hcl, "Canonicalize": True})


def register(hcl):
    return call("PUT", "/jobs", {"Job": parse(hcl)})


def until(what, check, seconds=25):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if check():
                return
        except (OSError, RuntimeError):
            pass
        time.sleep(0.2)
    raise RuntimeError(f"gave up waiting for {what}")


class Agent:
    def __init__(self, binary, folder):
        self.binary, self.folder, self.process = binary, folder, None

    def start(self, max_kill_timeout):
        config = self.folder / "agent.hcl"
        config.write_text(AGENT % {"dir": self.folder, "max": max_kill_timeout})
        log = open(self.folder / "agent.log", "a")
        # Its own process group, so that stopping the agent leaves the tasks alone.
        self.process = subprocess.Popen([self.binary, "agent", "-config", str(config)],
                                        stdout=log, stderr=log, start_new_session=True)
        until("a leader", lambda: call("GET", "/status/leader"))
        until("the node", lambda: any(n["Status"] == "ready" for n in call("GET", "/nodes")))
        time.sleep(3)

    def stop(self):
        self.process.send_signal(signal.SIGINT)
        self.process.wait(timeout=20)


def solver_job(name, version, folder, task="", kind="batch", group="", job="", docker=False, memory=20):
    run = f"""command = "{HERE}/solver.sh"
        args    = ["{folder}/{name}-{version}"]"""
    if docker:
        run = f"""image   = "python:3.11-slim"
        command = "bash"
        args    = ["{HERE}/solver.sh", "{folder}/{name}-{version}"]
        volumes = ["{HERE}:{HERE}", "{folder}:{folder}"]"""
    return f"""
job "{name}" {{
  type = "{kind}"
  {job}
  group "g" {{
    {group}
    restart {{
      attempts = 0
      mode     = "fail"
    }}
    task "solver" {{
      driver = "{"docker" if docker else "raw_exec"}"
      {task}
      config {{
        {run}
      }}
      resources {{
        cpu    = 50
        memory = {memory}
      }}
    }}
  }}
}}"""


def running(folder, name, version=1):
    until(f"{name} to start", (folder / f"{name}-{version}.hb").exists)
    time.sleep(1)


def grace(folder, name):
    """The signal the first process got, and the seconds it lived after that."""
    log, beat = folder / f"{name}-1", folder / f"{name}-1.hb"
    until(f"a signal for {name}", lambda: log.read_text().strip(), 30)
    until(f"the end of {name}", lambda: time.time() - beat.stat().st_mtime > 1)
    name, at = log.read_text().split()[:2]
    return {"signal": name, "seconds": round(float(beat.read_text().split()[-1]) - float(at), 1)}


def kill(value, name=None):
    return f'kill_timeout = "{value}"' + (f'\n      kill_signal = "{name}"' if name else "")


def record_plans():
    register(BASE)
    until("the base job", lambda: sum(
        a["ClientStatus"] == "running" for a in call("GET", "/job/plan-base/allocations")) == 2)
    time.sleep(4)
    edited = BASE.replace('THREADS = "8"', 'THREADS = "16"')
    special = {
        "Count down and a new environment variable": edited.replace(GROUP, "count = 1"),
        "Canary with a new environment variable": edited.replace("update {", "update {\n    canary = 2"),
    }

    def plan(case):
        title, old, new = case
        after = special.get(title) or BASE.replace(old, new, 1) if old != "" else BASE
        if old and after == BASE:
            raise RuntimeError(f"case changes nothing: {title}")
        answer = call("PUT", "/job/plan-base/plan", {"Job": parse(after), "Diff": True})
        groups = answer["Annotations"]["DesiredTGUpdates"]
        keys = {"Ignore": "ignore", "InPlaceUpdate": "in_place", "DestructiveUpdate": "destroy",
                "Place": "place", "Stop": "stop", "Canary": "canary"}
        return {"title": title, "after": after, "nomad": {
            g: {ours: u[theirs] for theirs, ours in keys.items()} for g, u in sorted(groups.items())}}

    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(plan, CASES))


def record_stops(agent, folder):
    steps = {
        "clamped": [kill("10s"), (2, kill("10s"))],
        "short": [kill("1s"), (2, kill("1s"))],
        "same-merge": [kill("1s"), (2, kill("3s"))],
        "in-place-first": [kill("1s"), (1, kill("3s")), (2, kill("3s"))],
        "default-signal": [kill("1s"), (2, kill("1s"))],
        "named-signal": [kill("1s", "SIGTERM"), (2, kill("1s", "SIGTERM"))],
        "docker-signal": [kill("1s"), (2, kill("1s"))],
        "docker-clamped": [kill("10s"), (2, kill("10s"))],
    }

    def play(name):
        first, *later = steps[name]
        docker = name.startswith("docker")
        register(solver_job(name, 1, folder, first, docker=docker))
        running(folder, name)
        for version, task in later:
            register(solver_job(name, version, folder, task, docker=docker))
            time.sleep(2)
        return grace(folder, name)

    with ThreadPoolExecutor(8) as pool:
        got = dict(zip(steps, pool.map(play, steps), strict=True))

    update = 'update {\n      canary = 1\n      min_healthy_time = "1s"\n      health_check = "task_states"\n    }'
    register(solver_job("canary", 1, folder, kill("1s"), "service", update))
    register(solver_job("parent", 1, folder, kill("1s"), job="parameterized {}"))
    child = call("PUT", "/job/parent/dispatch", {})["DispatchedJobID"]
    rolling = update.replace("canary = 1", "max_parallel = 1")
    # Healthy after 5 s at the earliest, and Nomad is told to wait 3 s.
    impatient = rolling.replace("}", '  healthy_deadline = "3s"\n      progress_deadline = "20s"\n    }') + "\n    count = 4"
    crowd = {"roll": rolling + "\n    count = 4", "shrink": "count = 4", "slow-start": impatient}
    for name, block in crowd.items():
        text = solver_job(name, 1, folder, kill("1s"), "service", block)
        register(text.replace(f"{name}-1\"", f'{name}-1-${{NOMAD_ALLOC_INDEX}}"'))
    for name in ("no-room", "no-room-batch"):
        register(solver_job(name, 1, folder, kill("1s"), "batch" if "batch" in name else "service"))
    for name in ("canary", "parent", "no-room", "no-room-batch"):
        running(folder, name)
    time.sleep(5)
    register(solver_job("canary", 2, folder, kill("1s"), "service", update))
    register(solver_job("parent", 2, folder, kill("1s"), job="parameterized {}"))
    for name in ("no-room", "no-room-batch"):
        register(solver_job(name, 2, folder, kill("1s"), "batch" if "batch" in name else "service", memory=900000))
    for name in crowd:
        until(f"four of {name}", lambda name=name: len(list(folder.glob(f"{name}-1-*.hb"))) == 4)
    register(solver_job("roll", 2, folder, kill("1s"), "service", rolling + "\n    count = 4"))
    text = solver_job("shrink", 1, folder, kill("1s"), "service", "count = 2")
    register(text.replace('shrink-1"', 'shrink-1-${NOMAD_ALLOC_INDEX}"'))
    register(solver_job("slow-start", 2, folder, kill("1s"), "service", impatient).replace(
        'task "solver" {', '''task "load" {
      lifecycle { hook = "prestart" }
      driver = "raw_exec"
      config {
        command = "/bin/sleep"
        args    = ["5"]
      }
    }
    task "solver" {'''))
    running(folder, "canary", 2)

    def signalled(name):
        logs = [folder / f"{name}-1-{i}" for i in range(4)]
        times = {i: float(log.read_text().split()[1]) for i, log in enumerate(logs) if log.read_text().strip()}
        return sorted(times, key=times.get)

    until("the rolling update", lambda: len(signalled("roll")) == 4, 40)
    got["rolling-order"] = {"stopped": signalled("roll")}
    got["count-down"] = {"stopped": sorted(signalled("shrink"))}
    until("the end of the slow rollout", lambda: call("GET", "/job/slow-start/deployment")["Status"] == "failed", 40)
    time.sleep(8)
    got["slow-start"] = {"stopped": signalled("slow-start"), "deployment": "failed"}

    def alive(name):
        return time.time() - (folder / f"{name}-1.hb").stat().st_mtime < 1

    got["canary"] = {"old_run_alive": alive("canary")}
    got["no-room"] = {"old_run_alive": alive("no-room")}
    got["no-room-batch"] = {"old_run_alive": alive("no-room-batch")}
    try:
        register(solver_job("refused", 1, folder, kill("1s"), "batch", update))
        got["batch-update-block"] = {"refused": False}
    except RuntimeError as error:
        got["batch-update-block"] = {"refused": "does not allow update block" in str(error)}
    got["dispatched-child"] = {"old_run_alive": alive("parent"), "job": child.split("/")[1].split("-")[0]}

    # The recovery: in-place change first, then a client restart, then the merge.
    register(solver_job("restart-timeout", 1, folder, kill("1s")))
    register(solver_job("restart-clamp", 1, folder, kill("10s")))
    register(solver_job("restart-signal", 1, folder, kill("1s")))
    register(solver_job("restart-docker", 1, folder, kill("1s"), docker=True))
    names = ("restart-timeout", "restart-clamp", "restart-signal", "restart-docker")
    for name in names:
        running(folder, name)
    register(solver_job("restart-timeout", 1, folder, kill("3s")))
    register(solver_job("restart-signal", 1, folder, kill("1s", "SIGTERM")))
    register(solver_job("restart-docker", 1, folder, kill("5s"), docker=True))
    time.sleep(2)
    agent.stop()
    agent.start("7s")
    survived = all(alive(name) for name in names)
    register(solver_job("restart-timeout", 2, folder, kill("3s")))
    register(solver_job("restart-clamp", 2, folder, kill("10s")))
    register(solver_job("restart-signal", 2, folder, kill("1s", "SIGTERM")))
    register(solver_job("restart-docker", 2, folder, kill("5s"), docker=True))
    with ThreadPoolExecutor(4) as pool:
        for name, seen in zip(names, pool.map(lambda n: grace(folder, n), names), strict=True):
            got[name] = seen | {"survived_client_restart": survived}
    return got


def main():
    binary = sys.argv[1]
    version = re.search(r"v([\d.]+)", subprocess.run(
        [binary, "version"], capture_output=True, text=True, check=True).stdout).group(1)
    folder = Path(tempfile.mkdtemp(prefix="nomad-record-"))
    agent = Agent(binary, folder)
    agent.start("4s")
    try:
        record = {"nomad": version, "before": BASE, "plans": record_plans(), "stops": record_stops(agent, folder)}
        OUT.write_text(json.dumps(record, indent=1) + "\n")
        for case in record["plans"]:
            print(case["title"], case["nomad"])
        print(json.dumps(record["stops"], indent=1))
    finally:
        for job in call("GET", "/jobs"):
            call("DELETE", f"/job/{urllib.parse.quote(job['ID'], safe='')}?purge=true")
        time.sleep(4)
        agent.stop()
        print("agent files left in", folder, "size", len(os.listdir(folder)))


if __name__ == "__main__":
    main()
