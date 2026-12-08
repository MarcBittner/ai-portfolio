"""The rule library: Sigma YAML, BM25 search, backtests and ATT&CK coverage."""
import math
import re
from collections import Counter

from detlib import sigma
from detlib.attack import BY_ID, TACTICS, TECHNIQUES
from detlib.telemetry import EVENTS, incident_ids

RULES_YAML = [
    """title: Encoded PowerShell command
id: lib-001
description: PowerShell started with a base64 encoded command, often used to hide the real command line.
tags: [attack.t1059.001]
logsource: {category: process_creation, product: windows}
detection:
  selection:
    Image|endswith: '\\powershell.exe'
    CommandLine|contains: [' -enc ', '-encodedcommand']
  condition: selection
""",
    """title: PowerShell download cradle
id: lib-002
description: PowerShell downloads and runs a script from the network in memory.
tags: [attack.t1059.001, attack.t1105]
logsource: {category: process_creation, product: windows}
detection:
  selection:
    Image|endswith: '\\powershell.exe'
    CommandLine|contains: ['DownloadString', 'Invoke-WebRequest', 'IEX (New-Object']
  condition: selection
""",
    """title: Command shell started by an Office application
id: lib-003
description: cmd.exe launched by Word or Excel, typical of a malicious macro.
tags: [attack.t1204.002, attack.t1059.003]
logsource: {category: process_creation, product: windows}
detection:
  selection:
    Image|endswith: '\\cmd.exe'
    ParentImage|endswith: ['\\winword.exe', '\\excel.exe']
  condition: selection
""",
    """title: WMI process creation
id: lib-004
description: wmic used to start a process, locally or on a remote system.
tags: [attack.t1047]
logsource: {category: process_creation, product: windows}
detection:
  selection:
    Image|endswith: '\\wmic.exe'
    CommandLine|contains: 'process call create'
  condition: selection
""",
    """title: Scheduled task created from the command line
id: lib-005
description: schtasks creates a task, a common persistence and execution method.
tags: [attack.t1053.005]
logsource: {category: process_creation, product: windows}
detection:
  selection:
    Image|endswith: '\\schtasks.exe'
    CommandLine|contains: '/create'
  condition: selection
""",
    """title: Rundll32 started by an Office application
id: lib-006
description: rundll32 launched by Word or Excel to run a payload.
tags: [attack.t1218.011]
logsource: {category: process_creation, product: windows}
detection:
  selection:
    Image|endswith: '\\rundll32.exe'
    ParentImage|endswith: ['\\winword.exe', '\\excel.exe']
  condition: selection
""",
    """title: Shadow copies deleted
id: lib-007
description: vssadmin or wmic removes volume shadow copies so backups cannot restore files.
tags: [attack.t1490]
logsource: {category: process_creation, product: windows}
detection:
  vss:
    Image|endswith: '\\vssadmin.exe'
    CommandLine|contains|all: ['delete', 'shadows']
  wmi:
    Image|endswith: '\\wmic.exe'
    CommandLine|contains|all: ['shadowcopy', 'delete']
  condition: 1 of *
""",
    """title: Local account created with net user
id: lib-008
description: net user with /add creates a local account.
tags: [attack.t1136.001]
logsource: {category: process_creation, product: windows}
detection:
  selection:
    Image|endswith: ['\\net.exe', '\\net1.exe']
    CommandLine|contains|all: ['user', '/add']
  condition: selection
""",
    """title: Run key persistence set with reg.exe
id: lib-009
description: reg add to a CurrentVersion Run key so a program starts at logon.
tags: [attack.t1547.001]
logsource: {category: process_creation, product: windows}
detection:
  selection:
    Image|endswith: '\\reg.exe'
    CommandLine|contains|all: ['add', 'currentversion\\run']
  condition: selection
""",
    """title: certutil used to download a file
id: lib-010
description: certutil -urlcache fetches a file from a URL, a living-off-the-land download.
tags: [attack.t1105]
logsource: {category: process_creation, product: windows}
detection:
  selection:
    Image|endswith: '\\certutil.exe'
    CommandLine|contains: ['-urlcache', '-split']
  condition: selection
""",
    """title: Remote system discovery with net view or nltest
id: lib-011
description: Enumerating domain controllers and hosts on the network.
tags: [attack.t1018]
logsource: {category: process_creation, product: windows}
detection:
  net:
    Image|endswith: '\\net.exe'
    CommandLine|contains: 'view'
  nltest:
    Image|endswith: '\\nltest.exe'
    CommandLine|contains: '/dclist'
  condition: net or nltest
""",
    """title: Okta password spray
id: lib-012
description: Many accounts fail sign-in from one address. Needs identity logs, not process creation.
tags: [attack.t1110.003]
logsource: {product: okta, service: system}
detection:
  selection:
    User|contains: 'login'
  condition: selection
""",
    """title: CloudTrail logging stopped
id: lib-013
description: StopLogging called on a CloudTrail trail. Needs cloud audit logs.
tags: [attack.t1562.008]
logsource: {product: aws, service: cloudtrail}
detection:
  selection:
    CommandLine|contains: 'StopLogging'
  condition: selection
""",
]
WINDOWS = {"category": "process_creation", "product": "windows"}
MAX_RULES = 60


def _tokens(s: str) -> list[str]:
    s = s.lower()
    return re.findall(r"t\d{4}(?:\.\d{3})?", s) + re.findall(r"[a-z0-9]+", s)


def _doc(r: dict) -> str:
    vals = []
    for n, s in r["detection"].items():
        if n != "condition":
            vals += [str(x) for v in s.values() for x in (v if isinstance(v, list) else [v])]
    return " ".join([r["title"], r.get("description", ""), " ".join(sigma.tags(r)), " ".join(vals)])


class Library:
    def __init__(self) -> None:
        self.rules: dict[str, dict] = {}
        self.yaml: dict[str, str] = {}
        for y in RULES_YAML:
            self.add(y)

    def add(self, y: str) -> dict:
        r = sigma.parse(y)
        if len(self.rules) >= MAX_RULES:
            raise sigma.SigmaError("library is full for this demo")
        self.rules[r["id"]] = r
        self.yaml[r["id"]] = y
        return r

    def testable(self, r: dict) -> bool:
        ls = r.get("logsource", {})
        return all(ls.get(k) == v for k, v in WINDOWS.items())

    def search(self, q: str, k: int = 5) -> list[dict]:
        docs = {i: _tokens(_doc(r)) for i, r in self.rules.items()}
        n = len(docs)
        avg = sum(len(d) for d in docs.values()) / n
        df = Counter(t for d in docs.values() for t in set(d))
        out = []
        for i, d in docs.items():
            c = Counter(d)
            s = 0.0
            for t in set(_tokens(q)):
                if t in c:
                    idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                    s += idf * c[t] * 2.2 / (c[t] + 1.2 * (0.25 + 0.75 * len(d) / avg))
            if s > 0:
                out.append((s, i))
        out.sort(key=lambda x: (-x[0], x[1]))
        return [{"id": i, "title": self.rules[i]["title"], "score": round(s, 2), "tags": sigma.tags(self.rules[i])} for s, i in out[:k]]

    def backtest(self, r: dict) -> dict:
        techs = sigma.tags(r)
        if not self.testable(r):
            return {"testable": False, "reason": "no telemetry for this log source in the demo (process creation only)", "techniques": techs}
        hit = [e for e in EVENTS if sigma.matches(r, e)]
        tp = [e for e in hit if any(e["_incident"].startswith(t + "#") for t in techs)]
        other = [e for e in hit if e["_incident"] and e not in tp]
        fp = [e for e in hit if e not in tp and e not in other]
        inc_all = set().union(*(incident_ids(t) for t in techs)) if techs else set()
        found = {e["_incident"] for e in tp}
        prec = len(tp) / (len(tp) + len(fp)) if (tp or fp) else 1.0
        return {
            "testable": True, "techniques": techs, "matched": len(hit), "true_positive": len(tp), "other_attack": len(other),
            "false_positive": len(fp), "decoy_hits": sum(1 for e in fp if e["_decoy"]), "incidents": len(inc_all), "incidents_found": len(found),
            "precision": round(prec, 3), "recall": round(len(found) / len(inc_all), 3) if inc_all else None,
            "events": [{"id": e["id"], "host": e["Computer"], "cmd": e["CommandLine"][:90],
                        "kind": "attack" if e in tp else "other-attack" if e in other else "decoy" if e["_decoy"] else "benign"} for e in hit[:8]],
        }

    def coverage(self) -> dict:
        rules_by_tech: dict[str, list[str]] = {}
        for i, r in self.rules.items():
            for t in sigma.tags(r):
                rules_by_tech.setdefault(t, []).append(i)
        cells = []
        for t in TECHNIQUES:
            ids = rules_by_tech.get(t["id"], [])
            bts = [self.backtest(self.rules[i]) for i in ids]
            seen = bool(incident_ids(t["id"]))
            tested = any(b.get("testable") and (b.get("recall") or 0) > 0 for b in bts)
            state = "tested" if tested else "untested" if ids else "gap"
            cells.append({"id": t["id"], "name": t["name"], "tactic": t["tactic"], "rules": ids, "state": state, "in_telemetry": seen})
        return {"tactics": TACTICS, "cells": cells,
                "covered": sum(1 for c in cells if c["rules"]), "total": len(cells), "tested": sum(1 for c in cells if c["state"] == "tested")}

    def gate(self, bt: dict) -> list[str]:
        if not bt.get("testable"):
            return [bt["reason"]]
        why = []
        if bt["precision"] < 0.9:
            why.append(f"precision {bt['precision']:.2f} is below 0.90: {bt['false_positive']} of {bt['matched']} matches are not attacks "
                       f"({bt['decoy_hits']} are known benign look-alikes)")
        if bt["recall"] is not None and bt["recall"] < 1.0:
            why.append(f"recall {bt['recall']:.2f}: found {bt['incidents_found']} of {bt['incidents']} planted incidents")
        if bt["matched"] == 0:
            why.append("the rule matches nothing on the telemetry")
        return why


def technique_name(tid: str) -> str:
    return BY_ID[tid]["name"] if tid in BY_ID else tid
