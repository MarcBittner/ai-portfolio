"""A database resize on a simulated cloud: six steps, one injected failure, four safeguards."""

STEPS = [
    ("snapshot", "Snapshot the current database"),
    ("provision", "Create the larger database"),
    ("restore", "Restore the snapshot into it"),
    ("sync", "Copy the writes made since the snapshot"),
    ("repoint", "Point the app at the new database"),
    ("retire", "Delete the old database"),
]
FAILURES = {
    "lost_reply": "The cloud did the work, but the reply timed out",
    "worker_killed": "The worker was killed after the work, and the job is delivered again",
    "disk_full": "The step keeps failing (disk full, quota, API error)",
}
SAFEGUARDS = {
    "retries": "Retry a failed call",
    "idempotency": "Idempotency key on every step",
    "fence": "Pause writes before the last copy",
    "rollback": "Undo finished steps on failure",
}
CUTOVER = 4
ATTEMPTS = 3


class Cloud:
    def __init__(self):
        self.databases = {"db-old": {"rows": 100}}
        self.snapshots = []
        self.endpoint = "db-old"
        self.accepted = 100
        self.fenced = False
        self.new = None
        self.keys = set()
        self.log = []

    def say(self, kind, text):
        self.log.append({"kind": kind, "text": text})

    def write(self, n=5):
        if not self.fenced and self.endpoint in self.databases:
            self.databases[self.endpoint]["rows"] += n
            self.accepted += n

    def apply(self, step, guards):
        if guards["idempotency"] and step in self.keys:
            self.say("ok", f"{step}: key already used, nothing done twice")
            return
        if step == "snapshot":
            self.snapshots.append(self.databases["db-old"]["rows"])
        elif step == "provision":
            self.new = f"db-new-{1 + sum(n.startswith('db-new') for n in self.databases)}"
            self.databases[self.new] = {"rows": 0}
        elif step == "restore":
            self.databases[self.new]["rows"] = self.snapshots[-1]
        elif step == "sync":
            self.fenced = guards["fence"]
            self.databases[self.new]["rows"] = self.databases["db-old"]["rows"]
        elif step == "repoint":
            self.endpoint = self.new
            self.fenced = False
        elif step == "retire":
            self.databases.pop("db-old", None)
        self.keys.add(step)
        self.say("ok", f"{step}: done")

    def undo(self, done):
        for step in reversed(done):
            if step == "repoint":
                self.endpoint = "db-old"
            elif step == "provision":
                for name in [n for n in self.databases if n.startswith("db-new")]:
                    del self.databases[name]
            elif step == "snapshot":
                self.snapshots.clear()
            self.say("undo", f"undid {step}")
        self.fenced = False


def run(fail_step=None, failure=None, guards=None):
    guards = {name: True for name in SAFEGUARDS} | (guards or {})
    cloud, done, state = Cloud(), [], "done"
    for index, (step, _) in enumerate(STEPS):
        broken = step == fail_step
        if broken and failure == "disk_full":
            tries = ATTEMPTS if guards["retries"] else 1
            for attempt in range(tries):
                cloud.say("bad", f"{step}: failed (try {attempt + 1} of {tries})")
            state = "stopped"
        elif broken:
            cloud.apply(step, guards)
            if failure == "lost_reply":
                cloud.say("bad", f"{step}: the reply timed out")
                if guards["retries"]:
                    cloud.apply(step, guards)
                else:
                    done.append(step)
                    state = "stopped"
            else:
                cloud.say("bad", f"{step}: worker killed before it recorded the step; job delivered again")
                cloud.apply(step, guards)
        else:
            cloud.apply(step, guards)
        if state == "stopped":
            if index > CUTOVER:
                state = "done, cleanup open"
                cloud.say("info", "The app already writes to the new database. Going back would lose writes: "
                                  "keep going forward and open a cleanup ticket.")
            elif guards["rollback"]:
                cloud.undo(done)
                state = "rolled back"
            else:
                state = "stuck half-way"
            break
        done.append(step)
        cloud.write()
    cloud.write()
    return report(cloud, state, fail_step, failure)


def report(cloud, state, fail_step, failure):
    serving = cloud.databases.get(cloud.endpoint, {"rows": 0})["rows"]
    lost = cloud.accepted - serving
    wanted = {cloud.endpoint} | ({"db-old"} if state == "done, cleanup open" else set())
    extra = sorted(set(cloud.databases) - wanted)
    problems = []
    if lost:
        problems.append(f"{lost} rows the customer wrote are missing from the database the app reads")
    if cloud.fenced:
        problems.append("Writes are still paused: the customer's app cannot save")
    if extra:
        problems.append(f"Left running and billed, with no owner: {', '.join(extra)}")
    if state == "stuck half-way":
        problems.append("The operation is half done and someone has to finish it by hand")
    return {
        "state": state,
        "safe": not problems,
        "problems": problems,
        "endpoint": cloud.endpoint,
        "accepted": cloud.accepted,
        "serving": serving,
        "databases": [{"name": n, "rows": d["rows"]} for n, d in cloud.databases.items()],
        "log": cloud.log,
        "note": note(state, problems, fail_step, failure),
    }


def note(state, problems, fail_step, failure):
    if not failure:
        head = "Resize run with no injected failure."
    else:
        head = f"Failure: {FAILURES[failure].lower()}, at step '{fail_step}'."
    return "\n".join([
        "INCIDENT FOLLOW-UP (made-up tenant)",
        head,
        f"Ended: {state}.",
        "Customer impact: " + ("; ".join(problems) if problems else "none") + ".",
        "Next: " + ("fix the safeguard, then keep this case as a test." if problems
                    else "keep this case as a test so it cannot page again."),
    ])


def drill(guards=None):
    cases = []
    for step, _ in STEPS:
        for failure in FAILURES:
            result = run(step, failure, guards)
            cases.append({"step": step, "failure": failure, "safe": result["safe"],
                          "state": result["state"], "problems": result["problems"]})
    return {"cases": cases, "safe": sum(c["safe"] for c in cases), "total": len(cases),
            "finished": sum(c["state"].startswith("done") for c in cases)}
