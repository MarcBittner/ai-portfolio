"""Find every place an old Windows server talks to, in the files it leaves behind."""

import csv
import io
import re
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from ipaddress import ip_address
from xml.parsers import expat

from .errors import InputError

NAME = r"[A-Za-z0-9_](?:[A-Za-z0-9_.-]{0,252}[A-Za-z0-9_])?"
SCHEMES = {"http": 80, "https": 443, "ftp": 21, "ftps": 990, "sftp": 22, "ssh": 22, "ldap": 389, "ldaps": 636,
           "net.tcp": 808, "amqp": 5672, "amqps": 5671, "ws": 80, "wss": 443, "redis": 6379}
URL = re.compile(rf"(?<![\w.])({'|'.join(map(re.escape, SCHEMES))})://(?:[^\s/@\"'<>]{{1,200}}@)?({NAME})(?::(\d{{1,5}}))?",
                 re.I)
UNC = re.compile(rf"(?<![\w:\\])\\\\({NAME})\\")
SQL = re.compile(
    r"(?<![\w ])\s{0,3}(?:data source|server|addr|address|network address)\s{0,3}=\s{0,3}(?:tcp:)?"
    rf"(\(local\)|\.|{NAME})(\\[\w$]+)?(?:\s{{0,3}},\s{{0,3}}(\d{{1,5}}))?", re.I)
SQL_HINT = re.compile(r"initial catalog|database\s*=|integrated security|user id|uid\s*=|trusted_connection", re.I)
SQL_TOOL = re.compile(rf"\b(?:sqlcmd|osql|bcp)\b.{{0,300}}?\s-S\s{{0,3}}[\"']?(?:tcp:)?(\(local\)|\.|{NAME})(\\[\w$]+)?"
                      r"(?:,(\d{1,5}))?")
SMTP = re.compile(rf"-SmtpServer\s{{1,5}}[\"']?({NAME})", re.I)
SMTP_PORT = re.compile(r"-Port\s{1,5}(\d{1,5})", re.I)
BARE = re.compile(rf"^({NAME}):(\d{{2,5}})(?:,.*)?$")
NOISE = {"www.w3.org", "schemas.microsoft.com", "schemas.xmlsoap.org", "tempuri.org"}
LOCAL = {".", "(local)", "localhost", "127.0.0.1", "::1"}
COMMENT = re.compile(r"^\s*(?:@?rem\b|::|#|')", re.I)
SECRETS = [
    (re.compile(r"((?:password|pwd|accountkey|sharedaccesskey|secret|token)\s*=\s*)[^;\"'\s]+", re.I), r"\1***"),
    (re.compile(r"://[^\s/@\"'<>]{1,200}@"), "://***@"),
    (re.compile(r"(\s-P\s*)\S+"), r"\1***"),
    (re.compile(r"(-Password\s+)\S+", re.I), r"\1***"),
    (re.compile(r"(key=\"[^\"]{0,80}(?:key|secret|password|pwd|token)[^\"]{0,80}\"\s+value=\")[^\"]*", re.I), r"\1***"),
]


@dataclass(frozen=True)
class Evidence:
    file: str
    line: int
    text: str


@dataclass(frozen=True)
class Ref:
    host: str
    port: int | None
    evidence: Evidence | None = None


@dataclass
class Connections:
    outbound: dict = field(default_factory=dict)
    inbound: dict = field(default_factory=dict)


@dataclass
class Task:
    name: str
    command: str
    next_run: str
    kind: str
    days: str
    months: str
    repeat: str
    evidence: Evidence


def mask(text: str) -> str:
    text = text[:4000]
    for pattern, by in SECRETS:
        text = pattern.sub(by, text)
    return text.strip()[:220]


def _port(text) -> int | None:
    return int(text) if text and 0 < int(text) <= 65535 else None


def _sql(match) -> Ref:
    host, instance, port = match.groups()
    host = "localhost" if host.lower() in LOCAL else host.lower()
    # A named instance picks its port at run time, so the file alone cannot tell it.
    return Ref(host, _port(port) or (None if instance else 1433))


def find_refs(text: str) -> Iterator[Ref]:
    text = text[:4000]
    seen = set()
    found = [Ref(m[2].lower(), _port(m[3]) or SCHEMES[m[1].lower()]) for m in URL.finditer(text)]
    found += [Ref(m[1].lower(), 445) for m in UNC.finditer(text)]
    if SQL_HINT.search(text):
        found += [_sql(m) for m in SQL.finditer(text)]
    found += [_sql(m) for m in SQL_TOOL.finditer(text)]
    for m in SMTP.finditer(text):
        port = SMTP_PORT.search(text)
        found.append(Ref(m[1].lower(), _port(port[1]) if port else 25))
    bare = BARE.match(text.strip())
    if bare and _port(bare[2]):
        found.append(Ref(bare[1].lower(), _port(bare[2])))
    for ref in found:
        if ref.host in LOCAL:
            ref = replace(ref, host="localhost")
        if ref.host not in NOISE and ref not in seen:
            seen.add(ref)
            yield ref


def _address(text: str):
    """'10.0.0.1:443' or '[fe80::1%4]:443' as (address, port)."""
    host, _, port = text.rpartition(":")
    return ip_address(host.strip("[]").split("%")[0]), int(port)


def read_connections(text: str) -> Connections:
    listening, rows = set(), []
    for number, raw in enumerate(text.splitlines(), 1):
        parts = raw.split()
        if len(parts) < 4 or parts[0].upper() != "TCP":
            continue
        try:
            local, remote = _address(parts[1]), _address(parts[2])
        except ValueError:
            raise InputError("This line has no readable addresses. Use netstat with -n.", number) from None
        if remote[1] == 0:
            listening.add(local[1])
        elif parts[3].upper() != "SYN_SENT" and not remote[0].is_loopback and local[0] != remote[0]:
            rows.append((local, remote, Evidence("connections", number, mask(" ".join(parts)))))
    if text.strip() and not rows and not listening:
        raise InputError("No TCP lines found. Paste the output of netstat -ano.")
    found = Connections()
    for local, remote, evidence in rows:
        if local[1] in listening:
            found.inbound.setdefault((local[1], remote[0]), []).append(evidence)
        else:
            found.outbound.setdefault((remote[0], remote[1]), []).append(evidence)
    return found


def read_hosts(text: str) -> dict:
    names = {}
    for number, raw in enumerate(text.splitlines(), 1):
        parts = raw.split("#")[0].split()
        if not parts:
            continue
        try:
            address = ip_address(parts[0].split("%")[0])
        except ValueError:
            raise InputError("A hosts line starts with an IP address.", number) from None
        for name in parts[1:]:
            names.setdefault(name.lower(), (address, Evidence("hosts", number, raw.strip()[:220])))
    return names


def read_webconfig(text: str) -> tuple[list[Ref], list[str]]:
    refs, encrypted, lines = [], [], text.splitlines()
    if not text.strip():
        return refs, encrypted
    parser = expat.ParserCreate()

    def doctype(*_):
        raise InputError("A DOCTYPE is not accepted here.", parser.CurrentLineNumber)

    def start(tag, attributes):
        line = parser.CurrentLineNumber
        if attributes.get("configProtectionProvider"):
            encrypted.append(tag)
        evidence = Evidence("webconfig", line, mask(lines[line - 1]))
        found = [ref for name, value in attributes.items() if not name.startswith("xmlns") for ref in find_refs(value)]
        if tag == "network" and attributes.get("host"):
            port = attributes.get("port", "")
            found.append(Ref(attributes["host"].lower(), _port(port if port.isdigit() else "") or 25))
        refs.extend(replace(ref, evidence=evidence) for ref in found)

    parser.StartDoctypeDeclHandler, parser.StartElementHandler = doctype, start
    try:
        # Lines are joined again so that the numbers match what the editor shows; the declared
        # encoding is dropped because the text has already been decoded.
        parser.Parse(re.sub(r"<\?xml[^>]*\?>", "", "\n".join(lines), count=1).encode(), True)
    except expat.ExpatError as error:
        raise InputError(f"Not valid XML: {expat.errors.messages[error.code]}.", error.lineno) from None
    return refs, encrypted


def read_tasks(text: str) -> list[Task]:
    tasks: list[Task] = []
    if not text.strip():
        return tasks
    header = None
    rows = csv.reader(io.StringIO(text))
    try:
        for row in rows:
            if "TaskName" in row:
                header = row
            elif header is None:
                raise InputError('The first line needs the English column names of "schtasks /query /fo CSV /v".', 1)
            elif len(row) == len(header):
                task = dict(zip(header, row, strict=True))
                if task["TaskName"].startswith("\\Microsoft\\") or task.get("Scheduled Task State") == "Disabled":
                    continue
                command = task.get("Task To Run", "")[:4000]
                tasks.append(Task(
                    name=task["TaskName"], command=command, next_run=task.get("Next Run Time", ""),
                    kind=task.get("Schedule Type", "").strip().lower(), days=task.get("Days", ""),
                    months=task.get("Months", ""), repeat=task.get("Repeat: Every", ""),
                    evidence=Evidence("tasks", rows.line_num, mask(f"{task['TaskName']}: {command}"))))
            elif row:
                raise InputError(f"{len(row)} columns here, {len(header)} in the heading.", rows.line_num)
    except csv.Error as error:
        raise InputError(f"Not valid CSV: {error}.", rows.line_num) from None
    return tasks


def read_scripts(text: str) -> dict[str, list[Ref]]:
    """Scripts pasted one after the other, each under a line '=== C:\\path\\name.cmd'."""
    scripts, current = {}, None
    for number, raw in enumerate(text.splitlines(), 1):
        if raw.startswith("==="):
            current = scripts.setdefault(raw.strip("= \t").lower(), [])
        elif raw.strip():
            if current is None:
                raise InputError("Put a line with === and the path above each script.", number)
            if not COMMENT.match(raw):
                evidence = Evidence("scripts", number, mask(raw))
                current.extend(replace(ref, evidence=evidence) for ref in find_refs(raw))
    return scripts
