"""Read-only investigation tools. Every call is recorded as evidence with the query it ran."""

from __future__ import annotations

import re
from statistics import mean
from typing import Any

from .telemetry import BASE, PROMQL, Incident


class Tools:
    def __init__(self, inc: Incident):
        self.inc = inc
        self.evidence: list[dict[str, Any]] = []

    def _ev(self, tool: str, query: str, summary: str, data: Any) -> str:
        eid = f"E{len(self.evidence) + 1}"
        self.evidence.append({"id": eid, "tool": tool, "query": query, "summary": summary, "data": data})
        return eid

    def metric(self, name: str, region: str, since: int, label: str = "") -> dict[str, Any]:
        s = self.inc.series[(name, region)]
        base = mean(s[5:45])
        win = s[since:]
        st = {"base": round(base, 3), "peak": round(max(win), 3), "low": round(min(win), 3),
              "last": round(mean(s[-5:]), 3), "region": region, "metric": name}
        q = PROMQL[name].format(r=region) + f"   # {self.inc.clock(since)} to {self.inc.clock(len(s) - 1)}"
        st["ev"] = self._ev("metrics", q, label or f"{name} in {region}: baseline {st['base']}, peak {st['peak']}, now {st['last']}",
                            {"series": s[::2], "start": 0, "step_min": 2, **st})
        return st

    def deploys(self, since: int, until: int, region: str) -> dict[str, Any]:
        hits = [d for d in self.inc.deploys if since <= d["t"] <= until and d["region"] == region]
        q = f'deploy_events{{service="range-image",region="{region}"}}   # {self.inc.clock(since)} to {self.inc.clock(until)}'
        rows = [{**d, "at": self.inc.clock(d["t"])} for d in hits]
        summ = ("; ".join(f"{d['at']} {d['region']} {d['from']} to {d['to']}" for d in rows)
                or f"no deploys in {region} in the window")
        return {"hits": hits, "ev": self._ev("deploys", q, summ, rows)}

    def config_diff(self, region: str) -> dict[str, Any]:
        diff = self.inc.config.get(region, [])
        q = f"diff declared (Terraform in git, {region}) vs live (launch template range-launch-template)"
        summ = ("; ".join(f"{d['key']}: declared {d['declared']}, live {d['live']}" for d in diff)
                or f"live config matches git in {region}")
        ev = [e for e in self.inc.config_events if e["region"] == region]
        return {"diff": diff, "events": ev, "ev": self._ev("config", q, summ, {"diff": diff, "events": ev})}

    def logs(self, pattern: str, region: str, since: int) -> dict[str, Any]:
        rx = re.compile(pattern, re.I)
        hits = [x for x in self.inc.logs if x["t"] >= since and rx.search(x["msg"]) and x["region"] == region]
        total = sum(x["count"] for x in hits)
        q = f'{{region="{region}"}} |~ "{pattern}"   # {self.inc.clock(since)} to now'
        rows = [{**x, "at": self.inc.clock(x["t"])} for x in hits]
        summ = f"{total:,} matching lines" + (f", e.g. \"{hits[0]['msg']}\"" if hits else "")
        return {"hits": hits, "total": total, "ev": self._ev("logs", q, summ, rows[:8])}

    def traces(self, region: str) -> dict[str, Any]:
        tr = [t for t in self.inc.traces if t["region"] == region]
        if not tr:
            return {"slowest": None, "ev": self._ev("traces", f"slowest range build traces in {region}", "no traces", [])}
        top = max(tr[0]["spans"][1:], key=lambda s: s["s"]) if len(tr[0]["spans"]) > 1 else tr[0]["spans"][0]
        summ = f"slowest range build {tr[0]['spans'][0]['s']} s; most of it in '{top['name']}' ({top['s']} s)"
        return {"slowest": top, "total_s": tr[0]["spans"][0]["s"],
                "ev": self._ev("traces", f"slowest range.build traces in {region}", summ, tr)}


def baseline(name: str) -> float:
    return BASE[name]
