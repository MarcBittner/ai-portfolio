"""Synthetic customer logs in three vendor shapes, with planted attacks and benign look-alikes.

Each event also carries a hidden answer key (incident id, decoy kind); rules cannot name those columns.
"""
import random

DAY = 86400
SEEDS = {"train": 1, "holdout": 2}

SCHEMA = ["ts", "source", "user", "host", "src_ip", "net", "action", "outcome", "process", "cmdline", "parent", "target"]

REQUIRED = {
    "edr": ["ts", "host", "user", "process", "cmdline", "parent"],
    "idp": ["ts", "user", "src_ip", "action", "outcome"],
    "cloud": ["ts", "user", "src_ip", "action", "outcome", "target"],
}

LABELS = {"edr": "Endpoint (EDR) process events", "idp": "Identity provider sign-in events", "cloud": "Cloud audit events"}

TECHNIQUES = {
    "T1059.001": {"name": "PowerShell", "tactic": "Execution", "source": "edr"},
    "T1110.003": {"name": "Password Spraying", "tactic": "Credential Access", "source": "idp"},
    "T1098.001": {"name": "Additional Cloud Credentials", "tactic": "Persistence", "source": "cloud"},
    "T1078": {"name": "Valid Accounts", "tactic": "Initial Access", "source": "idp"},
    "T1003": {"name": "OS Credential Dumping", "tactic": "Credential Access", "source": "edr"},
    "T1562.008": {"name": "Disable Cloud Logs", "tactic": "Defense Evasion", "source": "cloud"},
    "T1021.001": {"name": "Remote Desktop Protocol", "tactic": "Lateral Movement", "source": "edr"},
}

REPORTS = {
    "encoded-powershell": {
        "title": "Macro document launches encoded PowerShell",
        "technique": "T1059.001",
        "text": "A phishing document opens, and Word starts powershell.exe with an encoded command (-enc followed by a long base64 string) "
                "to download a second stage. Seen on workstations within minutes of the document opening.",
    },
    "password-spray": {
        "title": "Password spraying against single sign-on",
        "technique": "T1110.003",
        "text": "One external address tries a few common passwords against dozens of different accounts in a short period, "
                "producing many failed sign-ins for many users from the same source.",
    },
    "cloud-key-backdoor": {
        "title": "New access key created for another user",
        "technique": "T1098.001",
        "text": "After taking over an admin account, the actor creates an access key for a different user from an outside address "
                "to keep access if the admin password is reset.",
    },
}

ATTACKS = {
    "T1059.001": ("edr", "encoded-powershell"),
    "T1110.003": ("idp", "password-spray"),
    "T1098.001": ("cloud", "cloud-key-backdoor"),
}

_PROCS = [("chrome.exe", "explorer.exe", "chrome.exe --type=renderer"), ("outlook.exe", "explorer.exe", "outlook.exe"),
          ("teams.exe", "explorer.exe", "teams.exe --processStart"), ("code.exe", "explorer.exe", "code.exe ."),
          ("svchost.exe", "services.exe", "svchost.exe -k netsvcs"), ("powershell.exe", "explorer.exe", "powershell.exe -NoProfile Get-Process"),
          ("cmd.exe", "explorer.exe", "cmd.exe /c dir"), ("winword.exe", "explorer.exe", "winword.exe report.docx")]
_CLOUD_OPS = ["DescribeInstances", "ListBuckets", "GetObject", "PutObject", "AssumeRole", "DescribeVolumes", "ListUsers"]
_B64 = "SQBFAFgAIAAoAE4AZQB3AC0ATwBiAGoAZQBjAHQAIABOAGUAdAAuAFcAZQBiAEMAbABpAGUAbgB0ACkA"


def net_of(ip: str) -> str:
    if ip.startswith("10."):
        return "corp"
    if ip.startswith("172.16."):
        return "vpn"
    return "external"


def _users(rng: random.Random, n: int) -> list[str]:
    first = ["ana", "ben", "cai", "dee", "eli", "fay", "gus", "hal", "ivy", "jon", "kim", "lee", "max", "ned", "oli", "pia", "quin",
             "ron", "sia", "tom", "uma", "val", "wes", "xan", "yul", "zoe"]
    return [f"{rng.choice(first)}{rng.randrange(10, 99)}@corp.example" for _ in range(n)]


def _ext(rng: random.Random) -> str:
    return f"{rng.choice([45, 62, 91, 185, 203])}.{rng.randrange(1, 250)}.{rng.randrange(1, 250)}.{rng.randrange(1, 250)}"


def generate(replay: str = "train") -> dict[str, list[dict]]:
    """Returns raw records per source in the vendor field names, each with a `_key` answer-key dict."""
    rng = random.Random(SEEDS[replay] * 7919)
    users = sorted(set(_users(rng, 60)))
    hosts = [f"WS-{rng.randrange(100, 999)}" for _ in range(40)]
    edr: list[dict] = []
    idp: list[dict] = []
    cloud: list[dict] = []

    def e(ts, host, user, img, parent, cmd, incident=None, decoy=None):
        edr.append({"timestamp": ts, "ComputerName": host, "UserName": user, "ImageFileName": img, "ParentBaseFileName": parent,
                    "CommandLine": cmd, "event_simpleName": "ProcessRollup2", "aid": f"{rng.getrandbits(48):012x}",
                    "_key": {"incident": incident, "decoy": decoy}})

    def i(ts, user, ip, ok, incident=None, decoy=None):
        idp.append({"published": ts, "actor_alternateId": user, "actor_displayName": user.split("@")[0].title(),
                    "eventType": "user.session.start", "client_ipAddress": ip, "client_userAgent": "Mozilla/5.0",
                    "outcome_result": "SUCCESS" if ok else "FAILURE", "_key": {"incident": incident, "decoy": decoy}})

    def c(ts, user, op, ip, target="", err="", incident=None, decoy=None):
        cloud.append({"eventTime": ts, "userName": user, "eventName": op, "sourceIPAddress": ip, "targetUser": target,
                      "errorCode": err, "awsRegion": "us-east-1", "_key": {"incident": incident, "decoy": decoy}})

    for _ in range(1100):
        img, parent, cmd = rng.choice(_PROCS)
        e(rng.randrange(DAY), rng.choice(hosts), rng.choice(users), img, parent, cmd)
    for _ in range(800):
        i(rng.randrange(DAY), rng.choice(users), rng.choice([f"10.1.{rng.randrange(255)}.{rng.randrange(255)}", _ext(rng)]), True)
    for _ in range(40):
        i(rng.randrange(DAY), rng.choice(users), f"10.1.{rng.randrange(255)}.{rng.randrange(255)}", False)
    for _ in range(500):
        c(rng.randrange(DAY), rng.choice(users), rng.choice(_CLOUD_OPS), f"10.2.{rng.randrange(255)}.{rng.randrange(255)}")

    for n in range(3):
        t = rng.randrange(3600, DAY - 7200)
        host, user = rng.choice(hosts), rng.choice(users)
        for k in range(rng.randrange(1, 3)):
            e(t + k * 40, host, user, "powershell.exe", rng.choice(["winword.exe", "excel.exe", "outlook.exe"]),
              f"powershell.exe -nop -w hidden -enc {_B64}", incident=f"T1059.001#{n}")
    for _ in range(4):
        t = rng.randrange(3600, DAY - 7200)
        host = rng.choice(hosts)
        for k in range(rng.randrange(1, 3)):
            e(t + k * 90, host, "svc-sccm@corp.example", "powershell.exe", "ccmexec.exe",
              f"powershell.exe -ExecutionPolicy Bypass -EncodedCommand {_B64[:40]}", decoy="software-deploy")
    for _ in range(2):
        e(rng.randrange(DAY), rng.choice(hosts), rng.choice(users), "powershell.exe", "explorer.exe", "powershell.exe -NoProfile -File backup.ps1")

    for n in range(3):
        t = rng.randrange(3600, DAY - 7200)
        ip = _ext(rng)
        for k in range(rng.randrange(25, 40)):
            i(t + k * 25, rng.choice(users), ip, False, incident=f"T1110.003#{n}")
    vpn = f"172.16.{rng.randrange(255)}.{rng.randrange(255)}"
    t = rng.randrange(3600, DAY - 7200)
    for k in range(9):
        i(t + k * 120, users[k], vpn, False, decoy="vpn-gateway-nat")
    t = rng.randrange(3600, DAY - 7200)
    forgot = rng.choice(users)
    for k in range(6):
        i(t + k * 30, forgot, f"10.1.{rng.randrange(255)}.{rng.randrange(255)}", False)

    for n in range(3):
        t = rng.randrange(3600, DAY - 7200)
        admin = rng.choice(users)
        c(t, admin, "CreateAccessKey", _ext(rng), target=rng.choice(users), incident=f"T1098.001#{n}")
    for _ in range(6):
        c(rng.randrange(DAY), "svc-rotate@corp.example", "CreateAccessKey", "10.2.0.9", target=rng.choice(users), decoy="key-rotation-job")
    c(rng.randrange(DAY), rng.choice(users), "CreateAccessKey", "10.1.4.4", target="newhire77@corp.example")
    for _ in range(2):
        u = rng.choice(users)
        c(rng.randrange(DAY), u, "CreateAccessKey", f"10.1.{rng.randrange(255)}.4", target=u)

    return {"edr": edr, "idp": idp, "cloud": cloud}


def incidents(raw: dict[str, list[dict]]) -> dict[str, int]:
    out: dict[str, set] = {}
    for rows in raw.values():
        for r in rows:
            inc = r["_key"]["incident"]
            if inc:
                out.setdefault(inc.split("#")[0], set()).add(inc)
    return {k: len(v) for k, v in out.items()}
