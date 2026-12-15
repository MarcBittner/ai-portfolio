from __future__ import annotations

import threading
from datetime import date

from . import fixtures as fx

STATUSES = ("open", "in_progress", "remediated", "accepted")
LIVE = ("open", "in_progress")


class Store:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.hosts = {h["name"]: h for h in fx.hosts()}
        self.findings = {f["id"]: f for f in fx.findings()}
        self.creds = {c["id"]: c for c in fx.credentials()}

    def live_findings(self) -> list[dict]:
        return [f for f in self.findings.values() if f["status"] in LIVE]

    def score(self) -> int:
        return round(100 - sum(fx.WEIGHTS[f["severity"]] for f in self.live_findings()))

    def grade(self) -> str:
        s = self.score()
        return "A" if s >= 90 else "B" if s >= 80 else "C" if s >= 70 else "D"

    def coverage(self) -> int:
        return round(100 * sum(h["monitored"] for h in self.hosts.values()) / len(self.hosts))

    def mttr(self) -> float:
        days = list(fx.CLOSED_DAYS) + [f["closed_after_days"] for f in self.findings.values() if f["status"] == "remediated"]
        return round(sum(days) / len(days), 1)

    def open_critical(self) -> int:
        return sum(f["severity"] == "critical" for f in self.live_findings())

    def trend(self) -> list[int]:
        return [*fx.SCORE_HISTORY, self.score()]

    def roadmap(self) -> list[dict]:
        themes: dict[str, dict] = {}
        for f in self.live_findings():
            t = themes.setdefault(f["theme"], {"theme": f["theme"], "impact": 0.0, "effort_days": 0, "findings": []})
            t["impact"] += fx.WEIGHTS[f["severity"]]
            t["effort_days"] += f["effort_days"]
            t["findings"].append(f["id"])
        items = sorted(themes.values(), key=lambda t: (-t["impact"] / t["effort_days"], t["theme"]))
        for t in items:
            t["impact"] = round(t["impact"], 2)
            t["points_recovered"] = round(t["impact"], 1)
            t["ratio"] = round(t["impact"] / t["effort_days"], 2)
        return items[:3]

    def board_summary(self) -> str:
        crit = self.open_critical()
        live = len(self.live_findings())
        score = self.score()
        parts = [
            f"External posture for {fx.DOMAIN} is {score}/100 (grade {self.grade()}) across {len(self.hosts)} internet-facing hosts, "
            f"with {crit} critical and {live - crit} lower-severity findings open."
        ]
        orphan = [h for h in self.hosts.values() if h["forgotten"] and h["owner"] is None]
        if orphan:
            parts.append(f"{len(orphan)} forgotten staging hosts have no owner and are the fastest wins.")
        expiring = [h for h in self.hosts.values() if h["cert_days_left"] <= 30]
        if expiring:
            parts.append(f"{len(expiring)} certificates expire within 30 days.")
        road = self.roadmap()
        if road:
            r = road[0]
            parts.append(
                f"Highest-leverage move: {r['theme'].lower()}, about {r['effort_days']} engineer-days for roughly {r['points_recovered']} "
                f"posture points."
            )
        parts.append(f"Mean time to remediate is {self.mttr()} days; asset monitoring coverage is {self.coverage()}%.")
        return " ".join(parts)

    def apply_credential_links(self) -> None:
        admin_done = all(c["reset"] for c in self.creds.values() if c["role"] == "admin")
        all_done = all(c["reset"] for c in self.creds.values())
        for f in self.findings.values():
            if f["status"] not in LIVE or not f["linked_accounts"]:
                continue
            if (f["linked_accounts"] == ["admin"] and admin_done) or (f["linked_accounts"] == ["all"] and all_done):
                self.close(f)

    def close(self, f: dict) -> None:
        f["status"] = "remediated"
        f["closed_after_days"] = (fx.AS_OF - date.fromisoformat(f["first_seen"])).days

    def set_status(self, fid: str, status: str) -> dict:
        f = self.findings[fid]
        if status == "remediated":
            self.close(f)
        else:
            f["status"] = status
            f["closed_after_days"] = None
        return f

    def claim_host(self, name: str, owner: str) -> dict:
        h = self.hosts[name]
        h["owner"] = owner
        h["monitored"] = True
        return h

    def reset_credential(self, cid: str, value: bool = True) -> dict:
        c = self.creds[cid]
        c["reset"] = value
        self.apply_credential_links()
        return c

    def brief(self) -> dict:
        hosts = list(self.hosts.values())
        return {
            "domain": fx.DOMAIN, "as_of": fx.AS_OF.isoformat(), "score": self.score(), "grade": self.grade(),
            "hosts": len(hosts), "expiring_certs": sum(h["cert_days_left"] <= 30 for h in hosts),
            "forgotten_hosts": sum(h["forgotten"] and h["owner"] is None for h in hosts),
            "credential_hits": len(self.creds), "accounts_exposed": len({c["account"] for c in self.creds.values()}),
            "open_critical": self.open_critical(), "open_findings": len(self.live_findings()),
            "trend": self.trend(), "mode": "synthetic",
        }

    def cto(self) -> dict:
        return {
            "kpis": {
                "mttr_days": self.mttr(), "open_critical": self.open_critical(), "coverage_pct": self.coverage(),
                "score": self.score(), "trend": self.trend(), "trend_delta": self.score() - fx.SCORE_HISTORY[-1],
            },
            "roadmap": self.roadmap(),
            "board_summary": self.board_summary(),
        }


store = Store()
