"""Invented telemetry in ECS field names: a quiet baseline week and one replay day with planted attacks."""

from datetime import UTC, datetime, timedelta

BASE_DAY = datetime(2026, 3, 2, tzinfo=UTC)
PS = "C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe"


def _event(day: int, clock: str, **fields) -> dict:
    hour, minute, second = (int(x) for x in clock.split(":"))
    at = BASE_DAY + timedelta(days=day, hours=hour, minutes=minute, seconds=second)
    return {"@timestamp": at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            **{k.replace("__", "."): v for k, v in fields.items()}}


def _process(day, clock, host, user, parent, command, name=PS):
    return _event(day, clock, event__category="process", event__action="start", host__name=host,
                  user__name=user, process__parent__name=parent, process__name=name,
                  process__command_line=command)


def _login(day, clock, user, ip, outcome):
    return _event(day, clock, event__category="authentication", event__action="logon", event__outcome=outcome,
                  user__name=user, source__ip=ip)


def _key(day, clock, user, ip):
    return _event(day, clock, event__category="iam", event__action="CreateAccessKey", event__outcome="success",
                  cloud__provider="aws", user__name=user, source__ip=ip)


def _access(day, clock, host, source):
    return _event(day, clock, event__category="process", event__action="access", host__name=host,
                  process__name=source, target__process__name="lsass.exe")


def _agent(day, clock, host, action, **fields):
    return _event(day, clock, event__category="ai_agent", event__action=action, host__name=host,
                  user__name="build-agent", **fields)


def _spray(day, start_minute, ip, users, success_user):
    rows = [_login(day, f"09:{start_minute + i // 3:02d}:{i * 7 % 60:02d}", u, ip, "failure")
            for i, u in enumerate(users)]
    return rows + [_login(day, f"09:{start_minute + 5:02d}:00", success_user, ip, "success")]


STAFF = ["avery", "blair", "casey", "devon", "emery", "frankie", "harper", "jules"]


def baseline() -> list[dict]:
    rows = []
    for day in range(5):
        rows += [_login(day, f"08:0{i}:00", u, "10.20.0.15", "success") for i, u in enumerate(STAFF)]
        rows.append(_login(day, "08:30:00", "casey", "10.20.0.15", "failure"))
        rows.append(_key(day, "02:00:00", "svc-rotate-keys", "10.30.0.4"))
        rows.append(_access(day, "11:00:00", "wks-014", "edr-sensor.exe"))
        rows.append(_process(day, "03:00:00", "srv-files-01", "svc-deploy", "deploytool.exe",
                             "powershell.exe -NoProfile -EncodedCommand SQBuAHYAZQBuAHQAbwByAHkA"))
        rows.append(_process(day, "10:00:00", "wks-022", "harper", "explorer.exe",
                             "powershell.exe -File C:\\scripts\\map-drives.ps1"))
        rows.append(_agent(day, "12:00:00", "ci-runner-2", "file_read", file__path="/repo/README.md"))
        rows.append(_agent(day, "12:00:05", "ci-runner-2", "http_request", url__domain="pypi.org"))
    return _number(rows, "b")


def replay_day() -> tuple[list[dict], set[str]]:
    """The events of the day, and the ids that belong to an attack (rules never see this answer key)."""
    attack, benign = [], []
    attack.append(_process(7, "13:12:00", "wks-014", "devon", "winword.exe",
                           "powershell.exe -nop -w hidden -enc SQBFAFgAIAAoAE4AZQB3AC0A"))
    benign.append(_process(7, "03:00:00", "srv-files-01", "svc-deploy", "deploytool.exe",
                           "powershell.exe -NoProfile -EncodedCommand SQBuAHYAZQBuAHQAbwByAHkA"))
    benign.append(_process(7, "03:05:00", "srv-web-02", "svc-deploy", "deploytool.exe",
                           "powershell.exe -NoProfile -EncodedCommand VQBwAGQAYQB0AGUA"))
    benign.append(_process(7, "10:00:00", "wks-022", "harper", "explorer.exe",
                           "powershell.exe -File C:\\scripts\\map-drives.ps1"))
    attack += _spray(7, 2, "203.0.113.50", STAFF[:6], "emery")
    # Office NAT after a password-change deadline: many people mistype, then one gets in.
    benign += _spray(7, 30, "198.51.100.7", STAFF[2:8], "harper")
    attack.append(_key(7, "09:20:00", "emery", "203.0.113.50"))
    benign.append(_key(7, "02:00:00", "svc-rotate-keys", "10.30.0.4"))
    attack.append(_access(7, "13:20:00", "wks-014", "rundll32.exe"))
    benign.append(_access(7, "11:00:00", "wks-014", "edr-sensor.exe"))
    attack.append(_agent(7, "14:00:00", "ci-runner-2", "file_read", file__path="/home/ci/.aws/credentials"))
    attack.append(_agent(7, "14:00:09", "ci-runner-2", "http_request", url__domain="paste.example.net"))
    benign.append(_agent(7, "15:00:00", "ci-runner-4", "file_read", file__path="/repo/.env.example"))
    benign.append(_agent(7, "15:00:02", "ci-runner-4", "http_request", url__domain="pypi.org"))
    rows = _number(attack + benign, "r")
    return rows, {row["id"] for row in rows[: len(attack)]}


def _number(rows: list[dict], prefix: str) -> list[dict]:
    for index, row in enumerate(rows):
        row["id"] = f"{prefix}{index:03d}"
    return rows
