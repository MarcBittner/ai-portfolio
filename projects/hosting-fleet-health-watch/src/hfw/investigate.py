"""Turns one alert into evidence, a probable cause, next commands and a customer-safe update."""
from __future__ import annotations

from .detect import Alert, hours_to_full
from .fleet import Server


def _last(s: Server, m: str, upto: int) -> float:
    return s.series[m][upto]


def _cause(a: Alert, s: Server, upto: int) -> tuple[str, list[str], list[str], str]:
    g = lambda m: _last(s, m, upto)  # noqa: E731
    if a.metric in ("fpm_busy_pct", "ttfb_ms", "err5xx_pct") and s.role == "web":
        if g("fpm_busy_pct") >= 85 and g("cpu_pct") < 85:
            return ("PHP-FPM worker pool exhausted: requests queue for a free worker while CPU still has room, so latency climbs first and 5xx follow.",
                    [f"fpm busy {g('fpm_busy_pct'):g}% with CPU only {g('cpu_pct'):g}%", f"TTFB {g('ttfb_ms'):g} ms against a ~180 ms baseline", f"5xx {g('err5xx_pct'):g}%"],
                    ["curl -s localhost/fpm-status?full | head -40", "grep -c 'max_children' /var/log/php-fpm/error.log", "ss -s", "mysqladmin processlist | head"],
                    "Shift new sites off this node, then raise pm.max_children only if memory allows; find the slow plugin or uncached route holding workers.")
        return ("Resource saturation on the node.", [f"cpu {g('cpu_pct'):g}%", f"load {g('load1'):g}"], ["top -bn1 | head -20", "vmstat 1 5"], "Find the heaviest process and rebalance.")
    if a.metric == "disk_pct":
        eta = hours_to_full(s.series["disk_pct"][: upto + 1])
        return ("Database volume growing steadily; at the current slope it fills before the next maintenance window.",
                [f"disk {g('disk_pct'):g}% used", f"projected full in {eta} h" if eta else "growth flat", f"db threads {g('db_threads'):g} (up from ~24)"],
                ["df -h /var/lib/mysql", "du -xh /var/lib/mysql --max-depth=1 | sort -h | tail", "ls -lh /var/lib/mysql/*bin.0* | tail", "mysql -e 'SHOW PROCESSLIST'"],
                "Purge old binary logs, then find the table or backup job responsible; extend the volume before the forecast time.")
    if a.metric in ("mem_pct", "redis_evictions") and s.role == "cache":
        return ("Redis at its memory ceiling and evicting live keys: object-cache hit rate falls and pages fall back to MySQL.",
                [f"memory {g('mem_pct'):g}%", f"evictions {g('redis_evictions'):g}/min"],
                ["redis-cli info memory | head", "redis-cli --bigkeys", "redis-cli info stats | grep -E 'evicted|keyspace'"],
                "Find the key family without a TTL, set one, and raise maxmemory if the host has headroom.")
    return ("Metric moved away from its baseline; no known signature matched.", [f"{a.metric} = {a.value:g}"], ["journalctl -u nginx --since '30 min ago'"], "Watch for one more interval, then escalate.")


def investigate(a: Alert, s: Server, upto: int) -> dict:
    cause, evidence, commands, action = _cause(a, s, upto)
    impact = {"web": "Sites on this node load slowly and may return 5xx.", "db": "Writes will fail when the volume fills; every site using this database is affected.",
              "cache": "Sites keep working but slower; database load rises."}[s.role]
    return {"alert": a.dict(), "probable_cause": cause, "evidence": evidence, "commands": commands, "recommended_action": action, "customer_impact": impact,
            "status_update": status_update(a, s, impact, action)}


def status_update(a: Alert, s: Server, impact: str, action: str) -> str:
    stage = "Investigating" if a.severity == "warning" else "Identified"
    return (f"[{stage}] We are seeing {a.summary.split(' at ')[0].split(' drifting')[0]} on {s.id}. {impact} "
            f"Our platform team is working on it: {action} Next update in 30 minutes.")
