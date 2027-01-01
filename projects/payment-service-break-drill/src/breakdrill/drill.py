"""Runs one drill: keep payments arriving, break something real, notice it, run the playbook,
count what survived, put the service back."""

import http.client
import json
import os
import random
import re
import shutil
import signal
import ssl
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import pymysql

from . import rules
from .cluster import APP_PORTS, DB_PORTS, TLS_PORT, Cluster, find_binary, port_open

PACKAGE = Path(__file__).parent
TIME_LIMIT = 90

KINDS = {
    "primary": {"playbook": "failover", "weaknesses": ["behind"]},
    "table": {"playbook": "restore", "weaknesses": ["no_log", "untested"]},
    "app": {"playbook": "app", "weaknesses": []},
    "cert": {"playbook": "certificate", "weaknesses": []},
}
WAITS = (3, 8, 15)

# Wording as on AWS's page that maps PCI DSS 4.0 to AWS Config rules (linked on the page).
PCI = {
    "10.2.1": "Audit logs are implemented to support the detection of anomalies and suspicious activity, "
              "and the forensic analysis of events.",
    "10.3.3": "Audit logs are protected from destruction and unauthorized modifications.",
    "4.2.1": "PAN is protected with strong cryptography during transmission.",
    "3.2.1": "Storage of account data is kept to a minimum.",
}
EVIDENCE = {
    "backup": ("10.3.3", "The requirement speaks of audit logs; AWS's sample mapping lists database backups under it."),
    "audit": ("10.2.1", "The audit log names the account, the time and the statement."),
    "renew": ("4.2.1", "Payments travel over TLS, and this replaces a certificate that ran out."),
    "count": ("3.2.1", "The stored payments were searched for anything shaped like a card number."),
}
TASK_IDS = {
    "Fence the old primary, so it can only come back read-only": "fence",
    "Apply everything the replica has received": "apply",
    "How far behind is the replica?": "behind",
    "Promote the replica to primary": "promote",
    "Point the application at the new primary": "point",
    "Bring the old server back": "return",
    "Prove the old primary refuses a write": "refuse",
    "Stop all writes to the damaged database": "fence",
    "Find who deleted the table in the audit log": "audit",
    "Stop the replica, it copied the deletion": "stop_replica",
    "Start a new, empty database server": "new_server",
    "Load the backup": "load",
    "Replay the binary log": "replay",
    "Check the payments table is back": "check",
    "Point the application at the restored database": "point",
    "Read the end date of the certificate in use": "read_cert",
    "Issue a new certificate": "renew",
    "Check the new certificate before it goes live": "verify_cert",
    "Install the certificate": "install",
    "Reload Nginx": "reload",
    "Check what a client sees now": "handshake",
    "Check Nginx still answers through the other copy": "other_copy",
    "Start the stopped application server": "start_app",
    "Wait until it answers": "wait_app",
}


def task_source(playbook):
    """The YAML of each task, as written, keyed by task name."""
    text = (PACKAGE / "playbooks" / f"{playbook}.yml").read_text()
    blocks = re.split(r"\n(?=    - name: )", text)[1:]
    return {b.splitlines()[0].split("name: ", 1)[1]: "\n".join(line[4:] for line in b.rstrip().splitlines())
            for b in blocks}


class Client:
    """The shop's side: sends payments through Nginx over TLS and remembers nothing itself."""

    def __init__(self, ca):
        self.ca = ca

    def pay(self, key, amount=None):
        body = json.dumps({"token": "tok_test_" + key[:12], "amount_cents": amount or random.randint(100, 9000)})
        # A new context and connection each time, so a swapped certificate is seen at once.
        try:
            context = ssl.create_default_context(cafile=self.ca)
            conn = http.client.HTTPSConnection("127.0.0.1", TLS_PORT, context=context, timeout=4)
            try:
                conn.request("POST", "/pay", body, {"Idempotency-Key": key, "Content-Type": "application/json"})
                reply = conn.getresponse()
                return reply.status, reply.read().decode(errors="replace")
            finally:
                conn.close()
        except (OSError, http.client.HTTPException) as error:
            return 0, str(getattr(error, "reason", None) or error)


class Service:
    def __init__(self, state, rate=5.0):
        self.cluster = Cluster(state)
        self.client = Client(str(Path(state) / "tls" / "ca.crt"))
        self.rate = rate
        self.lock = threading.Lock()  # one drill or rebuild at a time
        self.traffic = threading.Lock()
        self.wanted_until = 0.0
        self.ready = False
        self.run_data = None
        self.closed = threading.Event()
        self.give_up = lambda: None  # called when the service cannot be put back
        self.in_drill = False
        self._forget()

    def _forget(self):
        self.accepted, self.pending, self.events = {}, [], []

    # life cycle
    def start(self):
        self.rebuild()
        threading.Thread(target=self._traffic_loop, daemon=True).start()

    def stop(self):
        self.closed.set()
        with self.traffic:
            self.cluster.down()

    def rebuild(self):
        """Put the service back as new."""
        with self.traffic:
            self.ready = False
            try:
                self.cluster.up()
            except Exception:
                self.give_up()
                raise
            self._forget()
            self.ready = True

    # traffic
    def watch(self):
        """Payments arrive only while somebody looks, so an idle page costs nothing."""
        self.wanted_until = time.time() + 20

    def _traffic_loop(self):
        while not self.closed.wait(1 / self.rate):
            if not (self.in_drill or time.time() < self.wanted_until):
                continue
            with self.traffic:
                if self.ready and not self.closed.is_set():
                    self._tick()
            if len(self.accepted) > 3000 and self.lock.acquire(blocking=False):
                try:
                    self.rebuild()
                finally:
                    self.lock.release()

    def _tick(self):
        for key in self.pending[:3]:
            self._send(key)
        self._send(str(uuid.uuid4()))

    def _send(self, key):
        status, _ = self.client.pay(key)
        ok = status in (200, 201)
        now = time.time()
        self.events.append((now, ok))
        if ok:
            self.accepted[key] = now
            if key in self.pending:
                self.pending.remove(key)
        elif key not in self.pending:
            self.pending.append(key)

    def parts(self):
        """Which parts of the service are alive right now, for the picture."""
        cluster = self.cluster
        if not self.ready or not cluster.endpoint.exists():
            return None
        target = cluster.target()
        parts = {name: "up" if port_open(DB_PORTS[name]) else "down" for name in DB_PORTS}
        parts.update({name: "up" if port_open(port) else "down" for name, port in APP_PORTS.items()})
        parts["nginx"] = "up" if cluster.running("nginx") else "down"
        parts["archive"] = "up" if cluster.running("archive") else "down"
        # The last payment answer tells whether the certificate and the table are usable.
        parts["payments"] = "up" if not self.events or self.events[-1][1] else "down"
        parts["primary"] = target
        parts["backup"] = (cluster.backup / "base.sql").exists()
        return parts

    # playbooks
    def _variables(self, name):
        # Every run starts clean: db-a takes the writes and db-b copies it, so the names are fixed.
        new = "db-c" if name == "restore" else "db-b"
        return {"state": str(self.cluster.state), "package": str(PACKAGE), "python": sys.executable,
                "ansible_python_interpreter": sys.executable, "mariadbd": find_binary("mariadbd"),
                "old": "db-a", "old_port": DB_PORTS["db-a"], "replica": "db-b",
                "new": new, "new_port": DB_PORTS[new]}

    def playbook(self, name, on_event=lambda e: None):
        state = self.cluster.state
        events = state / "ansible-events.jsonl"
        events.write_text("")
        if name == "restore" and not self.cluster.alive("db-c"):
            self.cluster.prepare_db("db-c")
        home = state / "ansible"
        env = {**os.environ, "DRILL_EVENTS": str(events), "ANSIBLE_STDOUT_CALLBACK": "drill_events",
               "ANSIBLE_CALLBACK_PLUGINS": str(PACKAGE / "callbacks"), "ANSIBLE_HOME": str(home),
               "ANSIBLE_LOCAL_TEMP": str(home / "local"), "ANSIBLE_REMOTE_TEMP": str(home / "remote"),
               "ANSIBLE_PIPELINING": "true", "ANSIBLE_FORKS": "1", "ANSIBLE_LOCALHOST_WARNING": "false",
               "ANSIBLE_INVENTORY_UNPARSED_WARNING": "false", "ANSIBLE_DEPRECATION_WARNINGS": "false",
               "MALLOC_ARENA_MAX": "1"}
        ansible = shutil.which("ansible-playbook") or str(Path(sys.executable).with_name("ansible-playbook"))
        command = [ansible, "-i", "localhost,", "-c", "local", "-e", json.dumps(self._variables(name)),
                   str(PACKAGE / "playbooks" / f"{name}.yml")]
        seen, changed, failed = 0, 0, []
        with open(state / "ansible.out", "w") as out:
            proc = subprocess.Popen(command, env=env, stdout=out, stderr=out, start_new_session=True)
            deadline = time.time() + TIME_LIMIT
            while True:
                done = proc.poll() is not None
                lines = events.read_text().split("\n")[:-1]
                for line in lines[seen:]:
                    event = json.loads(line)
                    changed += bool(event.get("changed"))
                    if event["status"] == "failed":
                        failed.append(event["task"])
                    on_event(event)
                seen = len(lines)
                if done:
                    break
                if time.time() > deadline:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                    raise RuntimeError("The playbook passed the time limit and was stopped.")
                time.sleep(0.1)
        if not seen:
            raise RuntimeError("Ansible did not start: " + (state / "ansible.out").read_text()[-600:])
        return {"changed": changed, "failed": failed, "exit": proc.returncode}

    # a drill
    def claim(self, kind, weakness=False, when=3):
        """Reserves the service. Returns the new run, or None when another drill has it."""
        if kind not in KINDS or when not in WAITS:
            raise ValueError("unknown choice")
        if weakness is True and KINDS[kind]["weaknesses"]:
            weakness = KINDS[kind]["weaknesses"][0]
        if weakness and weakness not in KINDS[kind]["weaknesses"]:
            raise ValueError("unknown choice")
        if not self.lock.acquire(blocking=False):
            return None
        self.run_data = {"id": uuid.uuid4().hex, "kind": kind, "weakness": weakness or None, "when": when,
                         "done": False, "phase": "Payments arriving", "steps": [], "result": None,
                         "error": None, "limits": rules.LIMITS, "broke_at": None}
        return self.run_data

    def run(self, kind, weakness=False, when=3, restore_after=True):
        run = self.claim(kind, weakness, when)
        if run is None:
            raise RuntimeError("another drill is running")
        return self.execute(run, restore_after)

    def execute(self, run, restore_after=True):
        """Runs a claimed drill and gives the service back, whatever happens."""
        try:
            self.in_drill = True
            self._drill(run)
        except Exception as error:  # noqa: BLE001 - whatever went wrong, say so and put the service back
            print(f"drill failed: {error}", file=sys.stderr, flush=True)
            run["error"] = "The drill itself stopped before it could finish. The service is being put back."
        finally:
            self.in_drill = False
            try:
                if restore_after:
                    run["phase"] = "Putting the service back"
                    self.rebuild()
            finally:
                run["phase"] = "Finished"
                run["done"] = True
                self.lock.release()
        return run

    def _step(self, run, step_id, title, log, status="ok", source="Drill controller", task=None):
        at = time.time() - run["broke_at"] if run["broke_at"] else None
        pci = None
        if step_id in EVIDENCE and status != "weak":
            number, why = EVIDENCE[step_id]
            pci = {"id": number, "text": PCI[number], "why": why}
        step = {"id": step_id, "title": title, "log": log, "status": status, "source": source, "task": task,
                "t": None if at is None else round(at, 1), "pci": pci}
        run["steps"].append(step)
        return step

    def _wait_accepted(self, count, seconds=20):
        end = time.time() + seconds
        while len(self.accepted) < count:
            if time.time() > end:
                raise RuntimeError("payments are not being accepted")
            time.sleep(0.1)

    def _drill(self, run):
        cluster, kind, weakness = self.cluster, run["kind"], run["weakness"]
        self._wait_accepted(len(self.accepted) + 8)
        if kind == "table":
            run["phase"] = "Taking a backup"
            self._backup(run, weakness)
            run["phase"] = "Payments arriving"
            time.sleep(run["when"])
        else:
            time.sleep(1.5)
        if weakness == "behind":
            run["phase"] = "The link to the replica is stalled"
            cluster.sql("db-b", "STOP SLAVE IO_THREAD")
            self._step(run, "stall", "The link to the replica stalls", "STOP SLAVE IO_THREAD on the replica, "
                       "5 seconds before the loss. Payments keep arriving at the primary.", status="weak")
            time.sleep(5)
        # What monitoring last saw: was the primary still waiting for its replica?
        semi_sync = kind != "primary" or cluster.semi_sync("db-a")
        (cluster.state / "monitor.json").write_text(json.dumps({"semi_sync": semi_sync}))

        before = len(self.accepted)
        run["phase"] = "Broken"
        run["broke_at"] = time.time()
        probe, what = self._break(run, kind)
        failures, error = 0, ""
        while failures < 3:
            ok, detail = probe()
            failures = 0 if ok else failures + 1
            error = detail or error
            if time.time() - run["broke_at"] > 20:
                raise RuntimeError("the monitor did not see the failure")
            time.sleep(0.25)
        self._step(run, "detect", "The monitor notices", f"{what} failed 3 checks in a row: {error}")

        run["phase"] = "Ansible is recovering"
        name = KINDS[kind]["playbook"]
        source = task_source(name)
        running = {}

        def on_event(event):
            task = event["task"]
            if event["status"] == "running":
                running[task] = self._step(run, TASK_IDS[task], task, "", status="running",
                                           source="Ansible task", task=source[task])
            else:
                step = running[task]
                step.update(status=event["status"], log=event["log"], t=round(event["at"] - run["broke_at"], 1))
                if event["status"] != "ok":  # a step that failed or was skipped is evidence for nothing
                    step["pci"] = None

        outcome = self.playbook(name, on_event)

        run["phase"] = "Counting payments"
        until = time.time() + (0 if outcome["exit"] else 20)
        while time.time() < until:
            _, recovered = rules.down_seconds(list(self.events), run["broke_at"], time.time())
            if recovered and not self.pending and time.time() - run["broke_at"] > 2:
                break
            time.sleep(0.2)
        self._count(run, before)

    def _break(self, run, kind):
        """Break one real thing. Returns the monitor's check for it and the check's name."""
        cluster = self.cluster
        if kind == "primary":
            pid = cluster.pid("db-a")
            cluster.kill_db("db-a")
            self._step(run, "break", "The primary database is taken away", f"kill -9 {pid} (mariadbd, port 3311)")
            return lambda: _probe(lambda: cluster.sql("db-a", "SELECT 1")), "SELECT 1 on the primary"
        if kind == "table":
            cluster.sql(cluster.target(), "DROP TABLE shop.payments")
            self._step(run, "break", "Somebody deletes the payments table", "DROP TABLE shop.payments")
            return (lambda: _probe(lambda: cluster.sql(cluster.target(), "SELECT 1 FROM shop.payments LIMIT 1")),
                    "Reading the payments table")
        if kind == "app":
            pid = cluster.app_pid("app-1")
            cluster.kill_app("app-1")
            self._step(run, "break", "One application server stops", f"kill -9 {pid} (application server 1)")
            return lambda: (port_open(APP_PORTS["app-1"]), "connection refused"), "Port 9001 of application server 1"
        tls = cluster.state / "tls"
        shutil.copy(tls / "expired.crt", tls / "live.crt")
        cluster.reload_nginx()
        end = subprocess.run(["openssl", "x509", "-noout", "-enddate", "-in", str(tls / "live.crt")],
                             capture_output=True, text=True, timeout=10, check=True).stdout.strip()
        self._step(run, "break", "The certificate has expired",
                   f"Nginx was reloaded with a certificate that says {end}.")
        return lambda: _handshake(str(tls / "ca.crt")), "The TLS handshake"

    def _backup(self, run, weakness):
        cluster = self.cluster
        if weakness == "no_log":
            cluster.kill("archive")
            shutil.rmtree(cluster.backup / "binlog", ignore_errors=True)
            self._step(run, "archive", "Copy of the binary log", "Switched off: no copy of the binary log is "
                       "being kept.", status="weak")
        path = cluster.backup / "base.sql"
        dump = subprocess.run(
            [find_binary("mariadb-dump"), "-S", str(cluster.sock(cluster.target())), "-u", "root",
             "--single-transaction", "--master-data=2", "shop"],
            capture_output=True, text=True, check=True, timeout=30).stdout
        if weakness == "untested":
            line = dump.index("INSERT INTO")
            path.write_text(dump[:line + (dump.index(";\n", line) - line) // 2])
            self._step(run, "backup", "Take a backup", "mariadb-dump wrote base.sql. The job stopped half way "
                       "through the rows, and nobody restored the file to find out.", status="weak")
            return
        path.write_text(dump)
        replica = ["mariadb", "-u", "root", "-S", str(cluster.sock("db-b"))]
        fresh = "SET sql_log_bin=0; DROP DATABASE IF EXISTS restore_test; CREATE DATABASE restore_test"
        subprocess.run([*replica, "-e", fresh], check=True, capture_output=True, timeout=30)
        subprocess.run([*replica, "--init-command=SET sql_log_bin=0", "restore_test"], input=dump, text=True,
                       check=True, capture_output=True, timeout=30)
        back = cluster.sql("db-b", "SELECT COUNT(*) n FROM restore_test.payments")[0]["n"]
        cluster.sql("db-b", "SET STATEMENT sql_log_bin=0 FOR DROP DATABASE restore_test")
        self._step(run, "backup", "Take a backup and test-restore it",
                   f"mariadb-dump wrote base.sql ({len(dump)} bytes). Test restore on the replica: {back} payments "
                   "came back.")

    def _count(self, run, before):
        cluster = self.cluster
        with self.traffic:  # hold the payments, so both sides of the count stand still
            down, recovered = rules.down_seconds(self.events, run["broke_at"], time.time())
            accepted = dict(self.accepted)
            stored = cluster.keys()
            lost = rules.count(accepted, stored)["lost"]
            refused = sum(1 for at, ok in self.events if at >= run["broke_at"] and not ok)
            # A shop whose reply got lost sends the same payment again, with the same key.
            held = set(stored)
            resent = [k for k in accepted if k in held][-15:]
            once = sum(1 for k in resent if self.client.pay(k)[0] == 200)
            stored = cluster.keys()
            doubled = rules.count(accepted, stored)["doubled"]
            card_like = 0
            if stored:
                card_like = cluster.sql(cluster.target(), "SELECT COUNT(*) n FROM shop.payments "
                                        "WHERE token REGEXP '[0-9]{13,19}'")[0]["n"]
        failed = next((s for s in run["steps"] if s["status"] == "failed"), None)
        verdict = rules.verdict(down, recovered, lost, doubled, failed["title"] if failed else None, rules.LIMITS)
        step = self._step(run, "count", "Count the payments",
                   f"Accepted (the shop was told yes): {len(accepted)}. Rows in the database now: {len(stored)}. "
                   f"Lost: {lost}. Doubled: {doubled}. Sent a second time: {len(resent)}, answered 'already "
                   f"recorded': {once}. Tokens that look like a card number: {card_like}.")
        if not stored:
            step["pci"] = None  # nothing was there to search
        run["result"] = {"down": down, "recovered": recovered, "accepted": len(accepted), "lost": lost,
                         "doubled": doubled, "resent": once, "refused": refused, "before": before,
                         "verdict": verdict}


def _probe(check):
    try:
        check()
        return True, ""
    except pymysql.Error as error:
        return False, str(error.args[-1])


def _handshake(ca):
    try:
        rules.handshake(ca)
        return True, ""
    except SystemExit as error:
        return False, str(error)
