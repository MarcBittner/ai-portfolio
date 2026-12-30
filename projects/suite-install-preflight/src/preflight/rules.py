"""Readiness rules for one environment. Versions and sizes are made-up sample values, not IBM's support matrix."""

from math import ceil, floor

from .model import Environment

OCP = ("4.16", "4.17", "4.18")
DATABASES = {"db2-11.5": True, "oracle-19c": True, "sqlserver-2022": True, "sqlserver-2017": False}
# (vCPU, GB of memory)
CORE = (20, 80)
APPS = {"manage": (8, 32), "monitor": (12, 48), "health": (6, 24), "predict": (8, 32), "mobile": (2, 8)}
PER_100_USERS = (4, 16)
USABLE = 0.75


def capacity(env: Environment) -> dict:
    need = [CORE[i] + sum(APPS[a][i] for a in env.apps) + PER_100_USERS[i] * ceil(env.users / 100) for i in (0, 1)]
    per_node = [env.vcpu * USABLE, env.ram_gb * USABLE]
    # One worker is held back so that a node can fail or be drained.
    usable = [floor((env.workers - 1) * p) for p in per_node]
    workers = max(3, max(ceil(need[i] / per_node[i]) for i in (0, 1)) + 1)
    return {
        "need_vcpu": need[0],
        "need_ram_gb": need[1],
        "have_vcpu": usable[0],
        "have_ram_gb": usable[1],
        "workers_needed": workers,
    }


def check(env: Environment) -> dict:
    found: list[dict] = []

    def add(level: str, area: str, rule: str, what: str, fix: str):
        found.append({"level": level, "area": area, "rule": rule, "found": what, "fix": fix})

    cap = capacity(env)
    upgrade = env.source != "new"

    if env.ocp not in OCP:
        add("block", "OpenShift", "ocp-version", f"OpenShift {env.ocp} is not in the sample list {', '.join(OCP)}.",
            "Move the cluster to a listed release before installing, and test operators after the update.")
    if env.workers < cap["workers_needed"]:
        add("block", "Sizing", "capacity",
            f"{env.workers} workers of {env.vcpu} vCPU / {env.ram_gb} GB carry {cap['have_vcpu']} vCPU and "
            f"{cap['have_ram_gb']} GB with one node down; the plan needs {cap['need_vcpu']} and {cap['need_ram_gb']}.",
            f"Go to {cap['workers_needed']} workers of this size, or use larger nodes.")
    if env.zones < 3:
        add("warn", "High availability", "zones", f"Workers sit in {env.zones} zone.",
            "Spread control plane and workers over 3 zones or racks, or record the single-site risk with the client.")
    if not env.rwo:
        add("block", "Storage", "storage-rwo", "No ReadWriteOnce storage class.",
            "Add a block storage class for the database, message broker and monitoring volumes.")
    if not env.rwx:
        add("block", "Storage", "storage-rwx", "No ReadWriteMany storage class.",
            "Add a shared file storage class for document attachments and integration folders.")
    if not DATABASES[env.database]:
        add("block", "Database", "db-version", f"{env.database} is not a listed Manage database in this sample.",
            "Plan a database upgrade or move first, and rehearse it with a copy of the data.")
    if not env.db_utf8:
        add("block", "Database", "db-charset", "The database character set is not UTF-8.",
            "Convert a copy to UTF-8, check truncated columns, and time the conversion for the cutover.")
    if not env.db_tls:
        add("warn", "Database", "db-tls", "Database connections are not encrypted.",
            "Enable TLS on the listener and load the database CA into the Manage configuration.")
    if env.kafka_brokers == 0:
        if "monitor" in env.apps:
            add("block", "Kafka", "kafka-missing", "Monitor is selected and there is no Kafka cluster.",
                "Deploy a 3-broker Kafka cluster with TLS before the Monitor install.")
    else:
        if env.kafka_brokers < 3:
            add("block", "Kafka", "kafka-brokers", f"Kafka has {env.kafka_brokers} broker(s).",
                "Run at least 3 brokers, replication factor 3 and min.insync.replicas 2.")
        if not env.kafka_tls:
            add("warn", "Kafka", "kafka-tls", "Kafka listeners are plain text.",
                "Use TLS listeners with authentication and per-topic access rules.")
    if env.cert_days < 30:
        add("block", "TLS and DNS", "cert-expiry", f"The wildcard certificate expires in {env.cert_days} day(s).",
            "Issue a certificate that outlives go-live and support, and automate its renewal.")
    elif env.cert_days < 90:
        add("warn", "TLS and DNS", "cert-soon", f"The wildcard certificate expires in {env.cert_days} days.",
            "Put the renewal in the go-live plan.")
    if not env.wildcard_dns:
        add("block", "TLS and DNS", "dns", "Wildcard DNS for the suite domain does not resolve.",
            "Create the wildcard record to the ingress load balancer and check it from a user network.")
    if env.identity == "local":
        add("warn", "Identity", "identity", "Users would be local accounts.",
            "Connect SAML or LDAP, map groups to security roles and keep one break-glass account.")
    if env.backup_hours >= env.rpo_hours:
        add("block", "Recovery", "rpo",
            f"Backups every {env.backup_hours} h cannot meet a recovery point of {env.rpo_hours} h.",
            f"Back up or ship database logs at least every {env.rpo_hours} h.")
    if env.restore_test_days is None:
        add("block", "Recovery", "restore-untested", "A restore has never been tested.",
            "Restore database, object store and cluster configuration into an empty project, and time it.")
    elif env.restore_test_days > 90:
        add("warn", "Recovery", "restore-old", f"The last restore test was {env.restore_test_days} days ago.",
            "Repeat the restore before cutover and write the measured time in the runbook.")
    if not env.monitoring:
        add("warn", "Operations", "monitoring", "No Prometheus and Grafana baseline.",
            "Turn on user workload monitoring and record CPU, memory, database and response-time baselines.")
    if upgrade and not env.rehearsed:
        add("block", "Migration", "rehearsal", "The upgrade has not been rehearsed on a copy of production.",
            "Run one full rehearsal, note each step's time and fix what failed before a date is agreed.")

    found.sort(key=lambda f: f["level"] != "block")
    blocks = sum(f["level"] == "block" for f in found)
    return {
        "go": blocks == 0,
        "blocks": blocks,
        "warns": len(found) - blocks,
        "capacity": cap,
        "findings": found,
        "plan": plan(env),
    }


def plan(env: Environment) -> list[dict]:
    def step(name: str, do: str, gate: str, back: str):
        return {"step": name, "do": do, "gate": gate, "rollback": back}

    upgrade = env.source != "new"
    steps = [
        step("Prerequisites", "Cluster, storage, DNS, certificate, database and identity checked with the script.",
             "Every blocker closed.", "Nothing is installed yet."),
        step("Suite core", "Install operators and the suite core; configure identity and licensing.",
             "An administrator signs in through the chosen identity.", "Delete the new project; nothing else changes."),
        step("Applications", f"Install {', '.join(a.title() for a in env.apps)} and connect the database.",
             "Each application pod is ready and a test record saves.", "Deactivate the application and redeploy it."),
    ]
    if upgrade:
        steps.append(step(
            "Data rehearsal", f"Copy {env.source} production data, run the database upgrade, time every step.",
            "Row counts match and users accept their main tasks.", "Drop the copy; the old system still runs."))
        steps.append(step(
            "Cutover", "Freeze changes, back up, run the timed upgrade, move integrations and DNS.",
            "Smoke tests pass before the go / no-go time.",
            "Restore the database backup and point DNS and integrations back at the old system."))
    else:
        steps.append(step(
            "Go-live", "Load data, enable integrations, open access to users.",
            "Smoke tests and a timed restore have passed.", "Close access and disable integrations."))
    steps.append(step("Handover", "Runbook, dashboards, alerts, backup schedule and support contacts.",
                      "Operations repeats one restore without help.", "Delivery team stays on call."))
    return steps
