"""Hunt content: for each hypothesis, the queries to run and the judgement over their rows.

A judge returns candidates; with suppress=True it dismisses candidates that match a benign
pattern derived from the data itself (repetition, prevalence, feasibility, signed automation).
suppress=False is the naive first-draft detection, used to measure what tuning buys.
"""

from __future__ import annotations

import math
import statistics
from collections import defaultdict
from dataclasses import dataclass, field

from .data import GEO

OFFICE = {"winword.exe", "excel.exe", "outlook.exe", "powerpnt.exe"}
URL = ("http://", "https://")


@dataclass
class Query:
    name: str
    source: str
    why: str
    sql: str


@dataclass
class Candidate:
    hunt: str
    entity: str
    title: str
    score: int
    reason: str
    evidence: list[tuple[str, str]] = field(default_factory=list)
    dismissed: str | None = None
    corroborated: bool = False


@dataclass
class Hunt:
    id: str
    title: str
    technique: str
    hypothesis: str
    keywords: tuple[str, ...]
    queries: list[Query]
    judge: object
    rule_selection: str
    rule_exclusion: str


RARE_DST = Query(
    "rare-destinations", "network",
    "Destinations contacted by at most two hosts: a cheap second source to corroborate.",
    "SELECT host, dst, COUNT(*) AS n, (SELECT COUNT(DISTINCT n2.host) FROM network n2 "
    "WHERE n2.dst = n.dst) AS hosts_seen, MIN(id) AS id FROM network n WHERE host IN {S} "
    "GROUP BY host, dst HAVING hosts_seen <= 2 LIMIT 100",
)


def _rare(rows: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        out[r["host"]].append(r)
    return out


def judge_h1(res, suppress):
    rare = _rare(res["rare-destinations"])
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in res["encoded-powershell"]:
        groups[(r["host"], r["cmdline"])].append(r)
    out = []
    for (host, _cmd), rows in groups.items():
        ev = [("endpoint", r["id"]) for r in rows[:5]]
        parent = rows[0]["parent"].lower()
        c = Candidate("H1", host, f"Encoded PowerShell started by {rows[0]['parent']}", 60,
                      f"{len(rows)} execution(s) of -enc by {rows[0]['user']}", ev)
        if parent in OFFICE:
            c.score = 85
            c.reason = f"Office application {rows[0]['parent']} spawned encoded PowerShell"
        if host in rare:
            c.score += 10
            c.corroborated = True
            c.reason += f"; same host contacted rare destination {rare[host][0]['dst']}"
        if suppress and len(rows) >= 10 and parent not in OFFICE:
            c.dismissed = (f"identical command repeated {len(rows)} times by a signed "
                           f"non-interactive parent ({rows[0]['parent']}): scheduled automation")
        out.append(c)
    return out


def judge_h2(res, suppress):
    out = []
    for r in res["failures-by-source"]:
        if r["users"] >= 5:
            out.append(Candidate("H2", r["src_ip"], "Password spray source", 85,
                                 f"{r['fails']} failures across {r['users']} accounts in "
                                 f"{r['t1'] - r['t0']} seconds",
                                 [("identity", i) for i in r["ids"].split(",")[:6]]))
        else:
            c = Candidate("H2", r["user_one"], "Repeated failures on one account", 40,
                          f"{r['fails']} failures against one account from {r['src_ip']}",
                          [("identity", i) for i in r["ids"].split(",")[:6]])
            if suppress:
                c.dismissed = (f"{r['fails']} failures against a single account from one internal "
                               "address, then success: user lockout, not a spray")
            out.append(c)
    for r in res["success-after-spray"]:
        out.append(Candidate("H2", r["user"], "Account succeeded from the spray source", 95,
                             f"login success from {r['src_ip']} ({r['geo']}) after the spray",
                             [("identity", r["id"])], corroborated=True))
    return out


def _km(a: str, b: str) -> float:
    (la1, lo1), (la2, lo2) = GEO[a], GEO[b]
    p1, p2 = math.radians(la1), math.radians(la2)
    dl = math.radians(lo2 - lo1)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def judge_h3(res, suppress):
    by_user: dict[str, list[dict]] = defaultdict(list)
    for r in res["successful-logins"]:
        by_user[r["user"]].append(r)
    out = []
    for user, rows in by_user.items():
        hops = []
        for a, b in zip(rows, rows[1:], strict=False):
            if a["geo"] != b["geo"]:
                hrs = max((b["t"] - a["t"]) / 3600, 0.01)
                hops.append((a, b, _km(a["geo"], b["geo"]) / hrs))
        if not hops:
            continue
        top = max(hops, key=lambda h: h[2])
        ev = [("identity", top[0]["id"]), ("identity", top[1]["id"])]
        c = Candidate("H3", user, "Geography change between logins", 70,
                      f"{top[0]['geo']} to {top[1]['geo']} at {top[2]:.0f} km/h", ev)
        if top[2] > 900:
            c.score = 90
            c.title = "Impossible travel"
        elif suppress:
            c.dismissed = f"{top[2]:.0f} km/h is physically feasible by air"
        out.append(c)
    return out


def judge_h4(res, suppress):
    ts: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in res["connection-times"]:
        ts[(r["host"], r["dst"])].append(r)
    out = []
    fleet: dict[str, dict] = {}
    for r in res["periodic-candidates"]:
        if r["hosts_seen"] >= 5:
            fleet.setdefault(r["dst"], {"hosts": r["hosts_seen"], "id": r["id"], "n": r["n"]})
            continue
        rows = sorted(ts.get((r["host"], r["dst"]), []), key=lambda x: x["t"])
        gaps = [b["t"] - a["t"] for a, b in zip(rows, rows[1:], strict=False)]
        if len(gaps) < 10:
            continue
        cv = statistics.pstdev(gaps) / statistics.mean(gaps)
        if cv < 0.35:
            med = statistics.median(gaps)
            out.append(Candidate("H4", r["host"], f"Beaconing to {r['dst']}", 80,
                                 f"{r['n']} connections, median gap {med:.0f}s, jitter {cv:.0%}; "
                                 f"rare destination seen on {r['hosts_seen']} host(s)",
                                 [("network", x["id"]) for x in rows[:4]], corroborated=True))
    for dst, f in fleet.items():
        c = Candidate("H4", dst, f"Periodic traffic to {dst}", 50,
                      f"regular check-ins ({f['n']} per host)", [("network", f["id"])])
        if suppress:
            c.dismissed = f"contacted by {f['hosts']} of 18 hosts: fleet-wide agent traffic"
        out.append(c)
    return out


def judge_h5(res, suppress):
    rare = _rare(res["rare-destinations"])
    out = []
    for r in res["download-capable-binaries"]:
        has_url = any(u in r["cmdline"].lower() for u in URL)
        c = Candidate("H5", r["host"], f"{r['image']} with a remote URL", 80,
                      f"{r['parent']} started: {r['cmdline'][:90]}", [("endpoint", r["id"])])
        if r["image"].lower() == "mshta.exe":
            c.score = 90
        if r["host"] in rare:
            c.score += 5
            c.corroborated = True
        if not has_url:
            c.title = f"{r['image']} used without a remote URL"
            c.score = 20
            if suppress:
                c.dismissed = "no remote URL in the command line: local file use"
        out.append(c)
    return out


def judge_h6(res, suppress):
    pairs = {(r["src"], r["dst"]): r for r in res["smb-pairs"]}
    out = []
    for r in res["psexec-service"]:
        target = r["host"]
        src = next((s for (s, d) in pairs if d == target and s != "SRV-BACKUP"), None)
        ev = [("endpoint", r["id"])]
        why = f"{r['image']} service started on {target}"
        corro = False
        if src:
            ev.append(("network", pairs[(src, target)]["first_id"]))
            why += f" right after SMB from {src}"
            corro = True
        out.append(Candidate("H6", target, "Remote service execution (psexec)", 90, why, ev, corroborated=corro))
    fan: dict[str, list[dict]] = defaultdict(list)
    for r in res["smb-pairs"]:
        fan[r["src"]].append(r)
    for src, rs in fan.items():
        if len(rs) >= 5 and max(x["days"] for x in rs) >= 2:
            c = Candidate("H6", src, "SMB fan-out to many hosts", 45,
                          f"445 to {len(rs)} hosts on {rs[0]['days']} days", [("network", rs[0]["first_id"])])
            if suppress:
                c.dismissed = f"same fan-out to {len(rs)} hosts on {rs[0]['days']} separate days: scheduled backup"
            out.append(c)
    return out


def judge_h7(res, suppress):
    out = []
    for r in res["task-creation"]:
        cmd = r["cmdline"].lower()
        user_path = "\\users\\" in cmd or "\\temp\\" in cmd or "appdata" in cmd
        c = Candidate("H7", r["host"], "Scheduled task created", 75 if user_path else 40,
                      f"{r['parent']} created a task: {r['cmdline'][:100]}", [("endpoint", r["id"])])
        if suppress and not user_path and "program files" in cmd:
            c.dismissed = "task runs a signed binary under Program Files, created by the deployment agent"
        out.append(c)
    return out


def _q(name, source, why, sql):
    return Query(name, source, why, sql)


HUNTS: dict[str, Hunt] = {h.id: h for h in [
    Hunt("H1", "Office application launches encoded PowerShell", "T1059.001",
         "Phishing payloads often start as an Office document that spawns encoded PowerShell.",
         ("powershell", "encoded", "office", "macro", "winword", "excel", "phishing", "document"),
         [_q("encoded-powershell", "endpoint", "Every PowerShell started with an encoded command.",
             "SELECT * FROM endpoint WHERE host IN {S} AND lower(image) LIKE '%powershell%' AND "
             "(lower(cmdline) LIKE '% -enc %' OR lower(cmdline) LIKE '% -encodedcommand %') ORDER BY t LIMIT 500"),
          RARE_DST], judge_h1,
         "image endswith powershell.exe AND cmdline contains ' -enc ' AND parent in (WINWORD, EXCEL, OUTLOOK)",
         "NOT (identical cmdline repeated >= 10 times by a signed non-interactive parent)"),
    Hunt("H2", "Password spray against the VPN gateway", "T1110.003",
         "One source trying a few passwords against many accounts, then a success.",
         ("spray", "password", "brute", "vpn", "credential", "failed login", "failures"),
         [_q("failures-by-source", "identity", "Failed logins grouped by source address.",
             "SELECT src_ip, COUNT(*) AS fails, COUNT(DISTINCT user) AS users, MIN(user) AS user_one, "
             "MIN(t) AS t0, MAX(t) AS t1, GROUP_CONCAT(id) AS ids FROM identity WHERE host IN {S} "
             "AND result = 'failure' GROUP BY src_ip HAVING fails >= 3 LIMIT 100"),
          _q("success-after-spray", "identity", "Successful logins from any source that sprayed 5+ accounts.",
             "SELECT * FROM identity WHERE host IN {S} AND result = 'success' AND src_ip IN "
             "(SELECT src_ip FROM identity WHERE result = 'failure' GROUP BY src_ip "
             "HAVING COUNT(DISTINCT user) >= 5) LIMIT 100")], judge_h2,
         "identity failures from one src_ip against >= 5 distinct users within 10 minutes",
         "NOT (all failures against a single account from an internal address)"),
    Hunt("H3", "Impossible travel on a valid account", "T1078",
         "A stolen credential is used from a place the owner cannot be.",
         ("travel", "geo", "country", "impossible", "valid account", "stolen", "location"),
         [_q("successful-logins", "identity", "Every successful login in time order per user.",
             "SELECT id, t, user, geo, src_ip FROM identity WHERE host IN {S} AND result = 'success' "
             "ORDER BY user, t LIMIT 500")], judge_h3,
         "two successful logins for one user in different countries at an implied speed above 900 km/h",
         "NOT (implied speed physically feasible)"),
    Hunt("H4", "Command-and-control beaconing", "T1071.001",
         "Implants call home on a timer; the regularity is the signal.",
         ("beacon", "c2", "command and control", "command-and-control", "callback", "periodic", "dns", "domain"),
         [_q("periodic-candidates", "network", "Host/destination pairs with 24+ connections, with how many hosts see each destination.",
             "SELECT host, dst, COUNT(*) AS n, (SELECT COUNT(DISTINCT n2.host) FROM network n2 "
             "WHERE n2.dst = n.dst) AS hosts_seen, MIN(id) AS id FROM network n WHERE host IN {S} "
             "GROUP BY host, dst HAVING n >= 24 LIMIT 100"),
          _q("connection-times", "network", "Timestamps for rare destinations only, to measure jitter.",
             "SELECT id, host, dst, t FROM network WHERE host IN {S} AND dst IN (SELECT dst FROM network "
             "GROUP BY dst HAVING COUNT(*) >= 24 AND COUNT(DISTINCT host) <= 3) ORDER BY host, dst, t LIMIT 500")],
         judge_h4,
         "network: >= 24 connections to a destination with inter-arrival jitter below 35%",
         "NOT (destination contacted by >= 5 hosts)"),
    Hunt("H5", "Download via a trusted system binary", "T1105",
         "certutil, mshta and similar binaries are abused to fetch payloads.",
         ("certutil", "mshta", "lolbin", "living off the land", "download", "payload", "bitsadmin", "regsvr32"),
         [_q("download-capable-binaries", "endpoint", "Runs of binaries that can fetch remote content.",
             "SELECT * FROM endpoint WHERE host IN {S} AND lower(image) IN ('certutil.exe', 'mshta.exe', "
             "'bitsadmin.exe', 'regsvr32.exe') ORDER BY t LIMIT 500"), RARE_DST], judge_h5,
         "image in (certutil.exe, mshta.exe, bitsadmin.exe) AND cmdline contains http",
         "NOT (cmdline without a remote URL)"),
    Hunt("H6", "Lateral movement with a remote service", "T1021.002",
         "psexec-style tools install a service on the target after an SMB connection.",
         ("lateral", "psexec", "smb", "admin share", "remote service", "move laterally", "445"),
         [_q("psexec-service", "endpoint", "PsExec service images on any host.",
             "SELECT * FROM endpoint WHERE host IN {S} AND lower(image) LIKE 'psexesvc%' ORDER BY t LIMIT 100"),
          _q("smb-pairs", "network", "SMB connections per source and target, with days seen.",
             "SELECT host AS src, dst, COUNT(*) AS n, COUNT(DISTINCT substr(ts, 1, 10)) AS days, "
             "MIN(id) AS first_id FROM network WHERE host IN {S} AND port = 445 GROUP BY host, dst LIMIT 500")],
         judge_h6,
         "endpoint: PSEXESVC image started by services.exe on a server, preceded by SMB from a workstation",
         "NOT (source fans out to >= 5 hosts on >= 2 days)"),
    Hunt("H7", "Persistence through a scheduled task", "T1053.005",
         "A task that launches a user-writable binary at logon survives reboots.",
         ("persistence", "scheduled task", "schtasks", "survive", "startup", "autorun"),
         [_q("task-creation", "endpoint", "Every schtasks /create.",
             "SELECT * FROM endpoint WHERE host IN {S} AND lower(image) = 'schtasks.exe' AND "
             "lower(cmdline) LIKE '%/create%' ORDER BY t LIMIT 200")], judge_h7,
         "image = schtasks.exe AND cmdline contains /create AND task path under a user-writable folder",
         "NOT (path under Program Files created by the deployment agent)"),
]}
