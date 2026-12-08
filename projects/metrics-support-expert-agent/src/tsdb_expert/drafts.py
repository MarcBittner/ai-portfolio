"""Draft configuration changes for each proposed action. Templates are fixed text with
the diagnosed target filled in: the agent proposes, a person reviews, nothing is applied."""

from __future__ import annotations

TEMPLATES = {
    "drop_label": {
        "title": "Drop {dimension} from {value} at the agent",
        "path": "vmagent/relabel.yml",
        "diff": ("+- action: labeldrop\n"
                 "+  if: '{{__name__=\"{value}\"}}'\n"
                 "+  regex: \"{dimension}\"\n"),
        "note": "The label is an identifier with one series per value; no dashboard needs it. "
                "Check that no query groups by it before rolling out.",
    },
    "stream_aggregate": {
        "title": "Aggregate {value} without {dimension} before storage",
        "path": "vmagent/stream-aggr.yml",
        "diff": ("+- match: '{{__name__=\"{value}\"}}'\n"
                 "+  interval: 1m\n"
                 "+  without: [{dimension}]\n"
                 "+  outputs: [sum_samples]\n"),
        "note": "Pods come and go on every rollout; the aggregate series stays the same across "
                "deploys. Keep per-pod data only where an alert needs it.",
    },
    "recording_rule": {
        "title": "Precompute the traffic rate with a recording rule",
        "path": "vmalert/rules/traffic.yml",
        "diff": ("+groups:\n"
                 "+  - name: traffic\n"
                 "+    interval: 1m\n"
                 "+    rules:\n"
                 "+      - record: service:http_requests:rate5m\n"
                 "+        expr: sum by (service) (rate({{__name__=~\"http_.*\"}}[5m]))\n"),
        "note": "The panel then reads one short series per service instead of scanning every "
                "http_* series for 30 days. Point the panel at the recorded name.",
    },
    "enable_dedup": {
        "title": "Deduplicate samples from the two replicas",
        "path": "deploy/cluster-values.yaml",
        "diff": ("+vmstorage:\n"
                 "+  extraArgs:\n"
                 "+    dedup.minScrapeInterval: 30s\n"
                 "+vmselect:\n"
                 "+  extraArgs:\n"
                 "+    dedup.minScrapeInterval: 30s\n"),
        "note": "Set it to the scrape interval of the replicas. Existing data is deduplicated "
                "during background merges, so old graphs improve over time.",
    },
    "raise_limit": {
        "title": "Raise the hourly new-series limit to {value}",
        "path": "deploy/cluster-values.yaml",
        "diff": ("-    storage.maxHourlySeries: {old}\n"
                 "+    storage.maxHourlySeries: {value}\n"),
        "note": "Growth is spread over many metrics, so no label is the culprit. Raise the "
                "limit together with memory and alert at 80 percent of it.",
    },
}


def build(kind: str, **fill) -> dict:
    t = TEMPLATES[kind]
    return {"title": t["title"].format(**fill), "path": t["path"],
            "diff": t["diff"].format(**fill), "note": t["note"],
            "status": "draft: not opened, not applied"}
