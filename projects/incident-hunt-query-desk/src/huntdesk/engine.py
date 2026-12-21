import re
import sqlite3

from .data import ARTIFACT_BYTES, C2, build, sha
from .kql import QueryError, to_sql

DB = build()
ROW_CAP = 200
_FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|create|attach|pragma|replace|vacuum|detach)\b", re.I)


def _run(sql: str, params=()) -> dict:
    budget = [0]

    def stop():
        budget[0] += 1
        return 1 if budget[0] > 2000 else 0

    DB.set_progress_handler(stop, 1000)
    cur = DB.execute(sql, params)
    cols = [c[0] for c in cur.description]
    try:
        rows = cur.fetchmany(ROW_CAP)
    finally:
        DB.set_progress_handler(None, 0)
    return {"columns": cols, "rows": [list(r) for r in rows], "truncated": len(rows) == ROW_CAP}


def _readonly(sql: str) -> str:
    s = sql.strip().rstrip(";")
    if ";" in s or not re.match(r"(?i)select\b", s):
        raise QueryError("one SELECT statement only")
    if _FORBIDDEN.search(s):
        raise QueryError("read-only console: that statement type is refused")
    if "--" in s or "/*" in s:
        raise QueryError("comments are refused")
    return s


def query(lang: str, text: str) -> dict:
    lang = lang.lower()
    try:
        if lang == "kql":
            sql, params = to_sql(text)
            return {"lang": lang, "executed_sql": sql, **_run(sql, params)}
        if lang in ("sql", "osquery"):
            s = _readonly(text)
            if lang == "osquery" and re.search(r"\b(SecurityEvent|Device\w+|ThreatIntel|CollectedArtifacts)\b", s):
                raise QueryError("osquery mode sees host tables only: processes, process_open_sockets, logon_sessions")
            return {"lang": lang, "executed_sql": s, **_run(s)}
    except sqlite3.Error as e:
        raise QueryError(f"query failed: {e}") from e
    raise QueryError("language must be kql, sql or osquery")


GUIDED = [
    {
        "id": "s1", "question": "Which hosts ran PowerShell with an encoded command?", "lang": "kql", "domain": "GCIH",
        "query": "DeviceProcessEvents | where FileName == 'powershell.exe' and ProcessCommandLine contains '-enc' | project Timestamp, DeviceName, AccountName, InitiatingProcessFileName",
        "reads": "Word spawned a hidden, encoded PowerShell on WKS-0142: a macro document, not an admin task.",
    },
    {
        "id": "s2", "question": "Did anything dump credentials?", "lang": "osquery", "domain": "GCFA",
        "query": "SELECT host, name, cmdline, parent, start_time FROM processes WHERE cmdline LIKE '%comsvcs.dll%MiniDump%'",
        "reads": "rundll32 wrote an LSASS dump four minutes after the macro ran. Treat every credential on WKS-0142 as stolen.",
    },
    {
        "id": "s3", "question": "Where did the stolen service account go?", "lang": "sql", "domain": "GCIA",
        "query": "SELECT TimeGenerated, Computer, EventID, Account, IpAddress FROM SecurityEvent WHERE Account = 'svc-backup' AND EventID IN ('4624','4625') ORDER BY TimeGenerated",
        "reads": "One failed and one successful remote desktop logon (type 10) to FILESRV-02 from 10.20.4.17, nine minutes after the dump.",
    },
    {
        "id": "s4", "question": "Which outbound destinations match threat intelligence?", "lang": "sql", "domain": "CISSP",
        "query": "SELECT n.Timestamp, n.DeviceName, n.RemoteIP, n.InitiatingProcessFileName, t.Source, t.Confidence FROM DeviceNetworkEvents n JOIN ThreatIntel t ON t.Indicator = n.RemoteIP WHERE t.Confidence = 'high' ORDER BY n.Timestamp",
        "reads": "Two connections to a high-confidence command-and-control address: one from the first laptop, one from the file server.",
    },
    {
        "id": "s5", "question": "What was staged and sent out?", "lang": "kql",  "domain": "GCFE",
        "query": "DeviceProcessEvents | where DeviceName == 'FILESRV-02' and AccountName == 'svc-backup' | project Timestamp, FileName, ProcessCommandLine",
        "reads": "Finance share archived to D:\\stage\\q1.7z, then uploaded to the same address. This is data theft, so customer notice duties start.",
    },
]

ROSTER = [
    {"name": "A. Rivera", "region": "NA", "certs": ["GCIH", "CISSP"]},
    {"name": "J. Lindqvist", "region": "EU", "certs": ["GCFA", "GCFE"]},
    {"name": "K. Tanaka", "region": "APAC", "certs": ["GCIH"]},
    {"name": "S. Brandt", "region": "EU", "certs": ["GCFE"]},
]
DOMAIN_NOTE = {
    "GCIH": "incident handling and attack techniques",
    "GCFA": "Windows artifact and memory forensics",
    "GCFE": "endpoint and disk forensics",
    "GCIA": "network traffic and log analysis",
    "CISSP": "security operations, risk and reporting",
}


def guided() -> dict:
    steps = []
    for s in GUIDED:
        r = query(s["lang"], s["query"])
        steps.append({**s, "result": r, "hits": len(r["rows"])})
    return {"steps": steps, "verdict": f"Confirmed intrusion: phishing macro to credential dump to file server staging and exfiltration to {C2}.", "coverage": coverage()}


def coverage() -> dict:
    holders = {d: [p["name"] for p in ROSTER if d in p["certs"]] for d in DOMAIN_NOTE}
    needed = [{"step": s["id"], "domain": s["domain"], "covers": DOMAIN_NOTE[s["domain"]], "holders": holders[s["domain"]]} for s in GUIDED]
    gaps = [n["domain"] for n in needed if not n["holders"]]
    return {"roster": ROSTER, "needed": needed, "gaps": sorted(set(gaps)), "note": "Invented responders. A gap means no one on the roster holds that credential, so route the step to a partner or train for it."}


def collection_plan(host: str) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9\-]{3,20}", host):
        raise QueryError("host name must be 3 to 20 letters, digits or hyphens")
    manifest = [{"path": p, "sha256": sha(b), "bytes": len(b)} for p, b in ARTIFACT_BYTES.items()]
    return {
        "host": host,
        "order_of_volatility": ["memory and process list", "network connections", "event logs", "prefetch and shell history", "disk images"],
        "commands": {
            "powershell": f"Invoke-Command -ComputerName {host} -ScriptBlock {{ Get-Process | Select Name,Id,Path; Get-NetTCPConnection | ? State -eq 'Established' }}",
            "velociraptor": f"SELECT * FROM Artifact.Windows.Forensics.Prefetch() WHERE ClientId = (SELECT client_id FROM clients() WHERE os_info.fqdn =~ '{host}')",
            "cylr": f"CyLR.exe -o \\\\evidence\\{host} -u collector",
        },
        "manifest": manifest,
        "chain_of_custody": "Every artifact is hashed at collection; re-hash on the analysis box and compare before use.",
        "simulated": "Nothing is sent to any host. The commands are generated text.",
    }


def verify_artifact(path: str, content: str) -> dict:
    expected = next((sha(b) for p, b in ARTIFACT_BYTES.items() if p == path), None)
    if expected is None:
        raise QueryError("unknown artifact path")
    got = sha(content.encode())
    return {"path": path, "expected": expected, "got": got, "match": got == expected}
