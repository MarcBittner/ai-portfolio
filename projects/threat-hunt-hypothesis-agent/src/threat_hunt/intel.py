"""Turn an advisory into hunts and an indicator sweep."""

from __future__ import annotations

import re

from .agent import run_sql
from .data import HOSTS
from .hunts import HUNTS

SAMPLE = (
    "ADVISORY (fictional): A financially motivated group sends Word and Excel lures (T1566.001). "
    "The documents start encoded PowerShell (T1059.001) which fetches a second stage with certutil "
    "from 203.0.113.50 (T1105) and beacons to cdn-update.xyz and static-sync.top (T1071.001). "
    "Operators spray VPN accounts from 185.220.101.44 (T1110.003), reuse valid accounts (T1078), "
    "move to file servers with PsExec (T1021.002) and persist with scheduled tasks (T1053.005). "
    "Payload hash: 9f2c1b7a4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4c5d6e7f8."
)

TTP = re.compile(r"\bT\d{4}(?:\.\d{3})?\b")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
DOMAIN = re.compile(r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:xyz|top|net|com|io|ru|cn|info)\b", re.I)
SHA256 = re.compile(r"\b[a-f0-9]{64}\b", re.I)


def analyse(text: str) -> dict:
    ttps = sorted(set(TTP.findall(text)))
    iocs = {"ips": sorted(set(IPV4.findall(text))), "domains": sorted({d.lower() for d in DOMAIN.findall(text)}),
            "sha256": sorted({h.lower() for h in SHA256.findall(text)})}
    proposed, gaps = [], []
    for t in ttps:
        hits = [h for h in HUNTS.values() if h.technique.startswith(t) or t.startswith(h.technique)]
        if hits:
            for h in hits:
                if h.id not in {p["hunt"] for p in proposed}:
                    proposed.append({"hunt": h.id, "title": h.title, "technique": h.technique,
                                     "because": f"advisory cites {t}", "hypothesis": h.hypothesis})
        else:
            gaps.append(t)
    ips, doms = iocs["ips"], iocs["domains"]
    if ips or doms:
        vals = ips + doms
        marks = ",".join("?" * len(vals))
        hosts = ",".join("?" * len(HOSTS))
        rows, _ = run_sql(
            f"SELECT 'network' AS source, id, ts, host, dst AS indicator FROM network WHERE host IN {{S}} "
            f"AND dst IN ({marks}) UNION ALL SELECT 'identity', id, ts, host, src_ip FROM identity "
            f"WHERE host IN ({hosts}) AND src_ip IN ({marks}) LIMIT 500", HOSTS, [*HOSTS, *vals, *HOSTS, *vals])
    else:
        rows = []
    return {"ttps": ttps, "iocs": iocs, "proposed": proposed, "content_gaps": gaps,
            "sweep_rows": len(rows), "sweep": _summ(rows)}


def _summ(rows):
    agg: dict[tuple[str, str], dict] = {}
    for r in rows:
        a = agg.setdefault((r["indicator"], r["host"]), {"indicator": r["indicator"], "host": r["host"],
                                                         "source": r["source"], "n": 0, "first": r["ts"]})
        a["n"] += 1
    return sorted(agg.values(), key=lambda x: -x["n"])[:12]
