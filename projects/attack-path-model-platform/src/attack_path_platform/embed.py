"""Asset banners to vectors, similarity search, and a small inverted-file index
whose recall is measured against exact search."""

from __future__ import annotations

import hashlib
import math
import random
import re

DIM = 4096

TEMPLATES = {
    "domain_controller": ["ldap 389 kerberos 88 smb 445", "Active Directory LDAP signing off",
                          "global catalog 3268 kerberos kdc", "netlogon sysvol share dns 53",
                          "windows server directory services"],
    "database": ["postgres 5432 accepting connections", "mysql 3306 root login enabled",
                 "mssql 1433 tds sa account", "mongodb 27017 no auth",
                 "oracle listener 1521"],
    "web_server": ["nginx 443 tls reverse proxy", "apache httpd 80 default page",
                   "iis 443 asp.net login form", "tomcat 8080 manager app",
                   "express api 3000 swagger docs"],
    "ci_server": ["jenkins 8080 script console", "gitlab runner registration token",
                  "build agent artifact repository 8081", "teamcity 8111 build queue",
                  "argo workflows pipeline ui 2746"],
    "workstation": ["rdp 3389 windows 11 desktop", "smb 445 user laptop shares",
                    "macos screen sharing 5900", "winrm 5985 office pc",
                    "printer driver spooler desktop session"],
    "network_device": ["snmp 161 public community switch", "ssh 22 router ios banner",
                       "firewall management https 4443 vpn", "telnet 23 access point",
                       "netflow collector core switch vlan"],
}
LABELS = tuple(TEMPLATES)
NOISE = ["ssh 22 openssh", "ntp 123", "prod subnet", "legacy host", "tls self-signed cert",
         "http 8080", "patched last quarter", "monitoring agent 9100", "eu region",
         "backup job nightly", "smb 445", "windows server"]


def corpus(per_label: int = 40, seed: int = 3) -> list[dict]:
    rng = random.Random(seed)
    out = []
    for label, phrases in TEMPLATES.items():
        for _ in range(per_label):
            parts = rng.sample(phrases, rng.choice([1, 1, 2])) + rng.sample(NOISE, 3)
            rng.shuffle(parts)
            out.append({"text": "; ".join(parts), "label": label})
    rng.shuffle(out)
    return [{"id": f"A{i:04d}", **a} for i, a in enumerate(out)]


def vector(text: str) -> dict[int, float]:
    words = re.findall(r"[a-z0-9.]+", text.lower())
    grams = words + [" ".join(p) for p in zip(words, words[1:], strict=False)]
    v: dict[int, float] = {}
    for g in grams:
        h = int(hashlib.md5(g.encode(), usedforsecurity=False).hexdigest()[:8], 16)
        v[h % DIM] = v.get(h % DIM, 0.0) + 1.0
    norm = math.sqrt(math.fsum(x * x for x in v.values())) or 1.0
    return {k: x / norm for k, x in v.items()}


def cosine(a: dict, b: dict) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(k, 0.0) for k, x in a.items())


class Index:
    def __init__(self, assets: list[dict], cells: int = 12, seed: int = 5):
        self.assets = assets
        self.vecs = [vector(a["text"]) for a in assets]
        rng = random.Random(seed)
        self.centers = [self.vecs[i] for i in rng.sample(range(len(assets)), cells)]
        for _ in range(4):
            members = self._assign()
            for c, ids in enumerate(members):
                if not ids:
                    continue
                mean: dict[int, float] = {}
                for i in ids:
                    for k, x in self.vecs[i].items():
                        mean[k] = mean.get(k, 0.0) + x
                norm = math.sqrt(math.fsum(x * x for x in mean.values()))
                self.centers[c] = {k: x / norm for k, x in mean.items()}
        self.members = self._assign()

    def _assign(self):
        out = [[] for _ in self.centers]
        for i, v in enumerate(self.vecs):
            out[max(range(len(self.centers)), key=lambda c: cosine(v, self.centers[c]))].append(i)
        return out

    def search(self, text: str, k: int = 5, probes: int | None = None) -> list[tuple[int, float]]:
        q = vector(text)
        if probes is None:
            ids = range(len(self.assets))
        else:
            order = sorted(range(len(self.centers)), key=lambda c: -cosine(q, self.centers[c]))
            ids = [i for c in order[:probes] for i in self.members[c]]
        return sorted(((i, cosine(q, self.vecs[i])) for i in ids), key=lambda s: (-s[1], s[0]))[:k]

    def recall(self, queries: list[str], probes: int, k: int = 5) -> dict:
        hit, scanned = 0, 0
        for q in queries:
            exact = self.search(q, k)
            floor = exact[-1][1] - 1e-9
            hit += min(k, sum(s >= floor for _, s in self.search(q, k, probes)))
            qv = vector(q)
            order = sorted(range(len(self.centers)), key=lambda c: -cosine(qv, self.centers[c]))
            scanned += sum(len(self.members[c]) for c in order[:probes])
        return {"probes": probes, "recall_at_5": round(hit / (k * len(queries)), 3),
                "scanned": round(scanned / (len(queries) * len(self.assets)), 3)}
