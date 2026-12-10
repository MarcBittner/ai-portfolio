"""Evidence, rules diagnosis, a model second reading, the fix gate and the post-incident review."""

from __future__ import annotations

import re

from . import llm, sim, slo

CAUSES = {
    "tenant_flood": "one customer's volume is starving the shared queue",
    "parser_release": "the new parser build cut parse throughput",
    "model_slow": "slow inline AI enrichment is holding the detection stage",
    "silent_source": "a connector stopped delivering events",
}


def metrics(key: str) -> dict:
    spec = sim.SPECS[key]
    cause = spec.cause
    volume = {c: sum(s.values()) for c, s in sim.CUSTOMERS.items()}
    if cause == "tenant_flood":
        volume[spec.customer] += round(sim.CUSTOMERS[spec.customer][spec.source] * 13.6)
    top = max(volume, key=volume.get)
    return {
        "top_customer": top,
        "top_share": round(100 * volume[top] / sum(volume.values())),
        "parse_cap": 300 if cause == "parser_release" else sim.PARSE_CAP,
        "detect_cap": 350 if cause == "model_slow" else sim.DETECT_CAP,
        "enrich_p95_ms": 8400 if cause == "model_slow" else 420,
        "parser_release_min_ago": 31 if cause == "parser_release" else 4300,
        "silent": (spec.customer, spec.source) if cause == "silent_source" else None,
    }


def evidence(key: str) -> list[dict]:
    m = metrics(key)
    release = ("31 minutes ago" if m["parser_release_min_ago"] < 60 else "3 days ago")
    connector = (f"{m['silent'][0]} {m['silent'][1]} connector: 0 events for 30 minutes; last API reply 401 token expired."
                 if m["silent"] else "All connectors delivered events in the last minute.")
    lines = [
        ("queue", f"Largest customer is {m['top_customer']} with {m['top_share']}% of incoming events."),
        ("parser", f"Parse stage capacity is {m['parse_cap']}k events/min (normal {sim.PARSE_CAP}k)."),
        ("deploy", f"Last parser release shipped {release}."),
        ("detect", f"Detection stage capacity is {m['detect_cap']}k events/min (normal {sim.DETECT_CAP}k)."),
        ("model", f"AI enrichment call p95 is {m['enrich_p95_ms']} ms (normal 420 ms); rules wait for it."),
        ("connector", connector),
    ]
    return [{"id": f"E{i}", "kind": k, "text": t} for i, (k, t) in enumerate(lines, 1)]


def rules(key: str) -> dict:
    m = metrics(key)
    if m["silent"]:
        cause, cites = "silent_source", ["E6"]
    elif m["parse_cap"] < sim.PARSE_CAP and m["parser_release_min_ago"] < 120:
        cause, cites = "parser_release", ["E2", "E3"]
    elif m["detect_cap"] < sim.DETECT_CAP and m["enrich_p95_ms"] > 2000:
        cause, cites = "model_slow", ["E4", "E5"]
    else:
        cause, cites = "tenant_flood", ["E1"]
    return {"cause": cause, "text": CAUSES[cause], "cites": cites}


SYSTEM = ("You triage a security event pipeline incident. Reply on one line exactly as: CAUSE=<id> EVIDENCE=<ids>. "
          "Cause ids: " + "; ".join(f"{k} = {v}" for k, v in CAUSES.items()) + ". Cite only the evidence lines that show the fault.")


def parse_reply(text: str, ids: set[str]) -> dict | None:
    cause = re.search(r"CAUSE\s*=\s*([a-z_]+)", text)
    cites = re.findall(r"\bE\d+\b", text.split("EVIDENCE", 1)[-1])
    if not cause or cause.group(1) not in CAUSES or not cites or any(c not in ids for c in cites):
        return None
    return {"cause": cause.group(1), "text": CAUSES[cause.group(1)], "cites": sorted(set(cites))}


def triage(key: str, visitor: str = "") -> dict:
    ev = evidence(key)
    verdict = rules(key)
    model: dict = {"used": False}
    try:
        reply = llm.chat(SYSTEM, "\n".join(f"{e['id']} {e['text']}" for e in ev), visitor, max_tokens=40, timeout=25)
        read = parse_reply(reply.text, {e["id"] for e in ev})
        if read is None:
            model = {"used": False, "why": "the reply did not name a known cause with real evidence ids", "label": reply.label}
        else:
            model = {"used": True, "label": reply.label, "tier": reply.tier, "agrees": read["cause"] == verdict["cause"], **read}
    except llm.LLMUnavailable as exc:
        model = {"used": False, "why": str(exc)}
    return {"rules": verdict, "model": model}


def gate(key: str, fix: str) -> dict:
    """Replay the pipeline with the fix applied now; allow it only if every customer recovers and nothing is lost."""
    after = sim.simulate(key, fix, until=sim.HORIZON)
    end = sim.HORIZON
    still = [c for c in after.lag if slo.bad(after, c, end)]
    recovered = None
    if not still:
        recovered = next(m for m in range(sim.NOW, end + 1)
                         if not any(slo.bad(after, c, x) for c in after.lag for x in range(m, end + 1)))
    if after.dropped:
        passes, reason = False, f"It would throw away {after.dropped:,.0f}k events that no rule has looked at. An attack inside them would never be seen."
    elif still:
        passes, reason = False, f"Replayed 30 minutes ahead, {len(still)} of {len(after.lag)} customers are still outside the objective."
    else:
        passes, reason = True, f"Replayed ahead: every customer is back inside the objective in {recovered - sim.NOW} minutes with no events lost."
    return {"fix": fix, "title": sim.FIXES[fix], "passes": passes, "reason": reason, "recovered_in": None if recovered is None else recovered - sim.NOW,
            "lag": after.lag}


FOLLOW_UPS = {
    "tenant_flood": ["Per-customer ingest quota with overflow to a dedicated consumer group", "Page on one customer holding over 40% of the queue"],
    "parser_release": ["Canary parser releases on 5% of partitions and compare events per CPU second",
                       "Roll back automatically when consumer lag grows for 5 minutes"],
    "model_slow": ["Run rules first and attach AI enrichment to the alert afterwards", "Timeout and circuit breaker on every model call in the pipeline"],
    "silent_source": ["Alert on silence per source, not only on lag", "Rotate connector credentials before expiry and track expiry dates in code"],
}

TERRAFORM = {
    "tenant_flood": ('customer_share', 'max by (customer) (ingest_share_ratio) > 0.4', '5m'),
    "parser_release": ('parser_lag_growth', 'deriv(consumer_lag_seconds{group="parser"}[5m]) > 0', '5m'),
    "model_slow": ('enrichment_latency', 'histogram_quantile(0.95, sum by (le) (rate(enrich_seconds_bucket[5m]))) > 2', '5m'),
    "silent_source": ('source_silent', 'time() - max by (customer, source) (last_event_timestamp_seconds) > 600', '1m'),
}


def terraform(cause: str) -> str:
    name, expr, hold = TERRAFORM[cause]
    return (f'resource "grafana_rule_group" "{name}" {{\n  name             = "{name}"\n  folder_uid       = var.folder_uid\n'
            f'  interval_seconds = 60\n  rule {{\n    name      = "{name}"\n    condition = "A"\n    for       = "{hold}"\n'
            f'    data {{\n      ref_id         = "A"\n      datasource_uid = var.prometheus_uid\n      relative_time_range {{\n'
            f'        from = 600\n        to   = 0\n      }}\n      model = jsonencode({{ refId = "A", instant = true, expr = {_quote(expr)} }})\n'
            f'    }}\n  }}\n}}\n')


def _quote(expr: str) -> str:
    return '"' + expr.replace('"', '\\"') + '"'


def review(key: str, fix: str, approver: str) -> dict:
    run = sim.simulate(key)
    minute, first = slo.opened_at(run)
    result = gate(key, fix)
    cause = rules(key)["cause"]
    hit = [c for c in run.lag if any(slo.bad(run, c, m) for m in range(sim.NOW + 1))]
    text = "\n".join([
        f"# Post-incident review: {sim.SPECS[key].title}",
        "",
        f"- Fault began at minute {sim.FAULT_AT}; paged at minute {minute} ({minute - sim.FAULT_AT} minutes to detect).",
        f"- First customers paging: {', '.join(first)}. Customers outside the objective: {len(hit)}.",
        f"- Cause: {CAUSES[cause]}.",
        f"- Fix: {result['title']}, approved by {approver}. Recovery {result['recovered_in']} minutes after approval.",
        "- Events lost: 0.",
        "",
        "## So it does not come back",
        *[f"- [ ] {f}" for f in FOLLOW_UPS[cause]],
    ])
    return {"markdown": text, "terraform": terraform(cause)}
