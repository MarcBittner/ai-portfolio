"""A seeded, fictional day of macOS telemetry: EDR process and file events, osquery launch items, firewall flows."""

import random
import sqlite3
from functools import lru_cache

SOURCES = {
    "process_events": ("EDR process", ["event_id", "ts", "host", "user", "parent", "path", "cmdline", "signed"]),
    "file_events": ("EDR file", ["event_id", "ts", "host", "process", "path", "action"]),
    "launch_items": ("osquery launchd", ["event_id", "ts", "host", "label", "plist_path", "program", "run_at_load"]),
    "network_events": ("firewall", ["event_id", "ts", "host", "process", "dest_domain", "dest_ip", "dest_port", "bytes_out", "action"]),
}
PREFIX = {"process_events": "P", "file_events": "F", "launch_items": "L", "network_events": "N"}
HOSTS = [f"mac-{i:02d}" for i in range(1, 31)]
TERMINAL = "/System/Applications/Utilities/Terminal.app/Contents/MacOS/Terminal"
MDM = "/usr/local/bin/mdm-agent"
C2_DOMAIN, C2_ALT, C2_IP = "cdn-sync-metrics.example", "api-telemetry-cdn.example", "203.0.113.44"


def _ts(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def generate(seed: int) -> tuple[dict[str, list[dict]], dict[str, set[str]]]:
    rng = random.Random(seed)
    rows: dict[str, list[dict]] = {t: [] for t in SOURCES}
    truth: dict[str, set[str]] = {h: set() for h in ("persistence", "pasterun", "privesc", "c2")}

    def add(table: str, minute: int, host: str, hunt: str = "", **cols) -> None:
        eid = f"{PREFIX[table]}{len(rows[table]) + 1:04d}"
        rows[table].append({"event_id": eid, "ts": _ts(minute), "host": host, **cols})
        if hunt:
            truth[hunt].add(eid)

    apps = ["/Applications/Slack.app/Contents/MacOS/Slack", "/Applications/Safari.app/Contents/MacOS/Safari",
            "/Applications/Visual Studio Code.app/Contents/MacOS/Electron", "/usr/bin/git", "/opt/homebrew/bin/node"]
    domains = [("slack.example", "198.51.100.10"), ("code.example", "198.51.100.11"), ("search.example", "198.51.100.12"), ("backup-vault.example", "198.51.100.20")]
    for _ in range(700):
        add("process_events", rng.randrange(1440), rng.choice(HOSTS), user="staff", parent="/sbin/launchd", path=(p := rng.choice(apps)), cmdline=p, signed=1)
    for _ in range(500):
        d, ip = rng.choice(domains)
        add("network_events", rng.randrange(1440), rng.choice(HOSTS), process=rng.choice(apps), dest_domain=d, dest_ip=ip, dest_port=443,
            bytes_out=rng.randrange(300, 90_000) if d != "backup-vault.example" else rng.randrange(40_000_000, 90_000_000), action="allow")
    for _ in range(300):
        h = rng.choice(HOSTS)
        add("file_events", rng.randrange(1440), h, process=rng.choice(apps), path=f"/Users/staff/Documents/notes-{rng.randrange(900)}.md", action="write")

    for h in HOSTS:
        add("launch_items", 1, h, label="com.vendor.mdm", plist_path="/Library/LaunchDaemons/com.vendor.mdm.plist", program=MDM, run_at_load=1)
    for h in rng.sample(HOSTS, 8):
        add("launch_items", rng.randrange(1440), h, label="com.chat.helper", plist_path="/Users/staff/Library/LaunchAgents/com.chat.helper.plist",
            program="/Users/staff/Library/Application Support/Chat/helper", run_at_load=1)
    for h in rng.sample(HOSTS, 3):
        add("launch_items", rng.randrange(1440), h, label="dev.sync", plist_path="/Users/staff/Library/LaunchAgents/dev.sync.plist",
            program="/opt/homebrew/bin/node", run_at_load=1)

    # Benign look-alikes: each shares one trait with an attack.
    for h in rng.sample(HOSTS, 4):
        m = rng.randrange(600, 1100)
        add("process_events", m, h, user="staff", parent=TERMINAL, path="/bin/bash", cmdline="bash -c 'curl -fsSL https://brew.example/install.sh | bash'", signed=1)
    for h in rng.sample(HOSTS, 5):
        add("process_events", rng.randrange(1440), h, user="root", parent=MDM, path="/usr/bin/osascript",
            cmdline="osascript -e 'display dialog \"Restart to finish updates\"'", signed=1)
    for h in rng.sample(HOSTS, 4):
        add("file_events", rng.randrange(1440), h, process=MDM, path="/etc/sudoers.d/mdm-support", action="write")
        add("file_events", rng.randrange(1440), h, process="/usr/sbin/installer", path="/Library/LaunchDaemons/com.printer.daemon.plist", action="write")

    victims = rng.sample(HOSTS, 3)
    for i, h in enumerate(victims):
        m = 540 + i * 170 + rng.randrange(60)
        add("process_events", m, h, "pasterun", user="staff", parent=TERMINAL, path="/bin/zsh",
            cmdline="zsh -c 'echo aHR0cHM6Ly9leGFtcGxl | base64 -d | sh'", signed=1)
        add("process_events", m + 1, h, "pasterun", user="staff", parent="/bin/sh", path="/usr/bin/osascript",
            cmdline="osascript -e 'display dialog \"macOS needs your password\" default answer \"\" with hidden answer'", signed=1)
        hidden = ["/Users/staff/.cache-agent/updater", "/Users/Shared/.sys/updater", "/private/tmp/.upd/updater"][i]
        add("file_events", m + 2, h, process="/bin/sh", path=hidden, action="write")
        add("file_events", m + 3, h, "privesc", process="/bin/sh", path="/etc/sudoers.d/zz-update" if i < 2 else "/Library/LaunchDaemons/com.apple.sysupdate.plist", action="write")
        add("launch_items", m + 4, h, "persistence", label="com.apple.softwareupdate.agent",
            plist_path="/Users/staff/Library/LaunchAgents/com.apple.softwareupdate.agent.plist", program=hidden, run_at_load=1)
        for k in range(3):
            add("network_events", m + 6 + k * 15, h, "c2", process=hidden, dest_domain=C2_ALT if i == 2 else C2_DOMAIN, dest_ip=C2_IP, dest_port=443,
                bytes_out=rng.randrange(800, 4000) if k else 2_400_000, action="allow")
    return rows, truth


@lru_cache(maxsize=8)
def database(seed: int, missing: str = "") -> tuple[sqlite3.Connection, dict[str, set[str]]]:
    rows, truth = generate(seed)
    db = sqlite3.connect(":memory:", check_same_thread=False)
    for table, (_, cols) in SOURCES.items():
        db.execute(f"CREATE TABLE {table} ({', '.join(cols)})")
        if table != missing:
            db.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * len(cols))})", [[r[c] for c in cols] for r in rows[table]])
    # Present so the guard has something real to refuse.
    db.execute("CREATE TABLE answer_key (hunt, event_id)")
    db.executemany("INSERT INTO answer_key VALUES (?, ?)", [(h, e) for h, ids in truth.items() for e in sorted(ids)])
    db.commit()
    return db, truth


def schema_text(tables: list[str]) -> str:
    return "\n".join(f"{t}({', '.join(SOURCES[t][1])})" for t in tables)
