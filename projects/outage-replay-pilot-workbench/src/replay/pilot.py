"""Turn a prospect's tool list into a pilot scope. Code decides: connectors, coverage of
each incident class, success criteria and the review checklist all come from tables."""

from __future__ import annotations

from replay.analysis import ALL_KINDS
from replay.replay import run, summarize
from replay.scenarios import SCENARIOS

TOOLS = {
    "kubernetes": ("Kubernetes", ("deploy", "config"),
                   "read-only ClusterRole: get, list, watch on deployments, pods, events"),
    "github-actions": ("GitHub Actions", ("deploy",),
                       "GitHub App, read-only: deployments and workflow runs"),
    "terraform": ("Terraform", ("iac",),
                  "read-only run history and plan diffs; no apply rights"),
    "datadog": ("Datadog", ("logs", "traces"),
                "API and app key limited to logs read and APM read"),
    "splunk": ("Splunk", ("logs",), "search token on named indexes, read-only role"),
    "tempo": ("OpenTelemetry and Tempo", ("traces",), "read access to the trace query API"),
    "feature-flags": ("Feature-flag service", ("flag",), "read-only audit log of flag changes"),
    "prometheus-grafana": ("Prometheus and Grafana", (),
                           "read-only query API; metrics give alert context, not replay signal"),
    "pagerduty": ("PagerDuty", (), "read-only incidents API; alert source"),
}
PRESETS = {
    "fintech-k8s": ("Payments company on Kubernetes",
                    ["kubernetes", "github-actions", "terraform", "datadog", "feature-flags",
                     "pagerduty"]),
    "marketplace-logs": ("Marketplace on a log platform",
                         ["kubernetes", "github-actions", "splunk", "prometheus-grafana",
                          "pagerduty"]),
}
CLASS_NEEDS = {"deploy": "deploy events", "flag": "flag-change events",
               "iac": "infrastructure-as-code change events"}


def kinds_for(tools: list[str]) -> list[str]:
    got = {k for t in tools if t in TOOLS for k in TOOLS[t][1]}
    return [k for k in ALL_KINDS if k in got]


def plan(tools: list[str]) -> dict:
    tools = [t for t in tools if t in TOOLS]
    kinds = kinds_for(tools)
    classes = []
    for sid, sc in SCENARIOS.items():
        if sc.cause_kind is None:
            continue
        missing = [n for n, ok in (("logs", "logs" in kinds), (sc.cause_kind, sc.cause_kind in kinds))
                   if not ok]
        cards = [run(sid, s, kinds)["card"] for s in range(4)]
        classes.append({"scenario": sid, "title": sc.title, "covered": not missing,
                        "missing": [CLASS_NEEDS.get(m, m) for m in missing],
                        "replayed_correct": summarize(cards)["correct"]})
    covered = [c for c in classes if c["covered"]]
    gaps = [c for c in classes if not c["covered"]]
    connectors = [{"id": t, "name": TOOLS[t][0], "access": TOOLS[t][2], "signals": list(TOOLS[t][1])}
                  for t in tools]
    items, n = [], 0

    def item(text, group):
        nonlocal n
        n += 1
        items.append({"id": f"P{n}", "group": group, "text": text})

    for c in connectors:
        item(f"Issue a {c['name']} credential with {c['access']}.", "Access")
    item("Pilot is read-only: proposed fixes are shown with their evidence and never applied.", "Security")
    item("Agree where log and trace data is processed and how long it is kept.", "Security")
    item("Security review packet: data flow diagram, subprocessors, SSO and role mapping.", "Security")
    item("Legal and procurement: data processing terms and the pilot order form.", "Procurement")
    for g in gaps:
        item(f"Coverage gap for '{g['title']}': add {', '.join(g['missing'])} or scope it out.", "Scope")
    item(f"Replay {len(covered)} incident classes on your history before going live.", "Evaluation")
    criteria = [
        f"Correct root cause named within 5 minutes of the alert on {len(covered)} of "
        f"{len(classes)} incident classes replayed.",
        "Every cited log, span and change id exists in your data.",
        "No mutating action taken by the agent during the pilot.",
    ]
    return {"tools": tools, "kinds": kinds, "connectors": connectors, "classes": classes,
            "checklist": items, "success_criteria": criteria,
            "milestones": [("Week 1", "Credentials issued, connectors read-only and verified"),
                           ("Week 2", "Replay of your last incidents; review misses with your team"),
                           ("Week 3", "Shadow mode on live alerts, no actions"),
                           ("Week 4", "Readout against the success criteria; go or no-go")]}
