"""Draft pull requests for each proposed action. Templates are fixed text with the
target filled in: the agent proposes a change a human reviews, it never applies one."""

from __future__ import annotations

_TEMPLATES = {
    "rollback": {
        "title": "Roll back {stage} workers to the previous build",
        "path": "deploy/k8s/{stage}-worker.yaml",
        "diff": ("@@ spec.template.spec.containers[0]\n"
                 "-        image: registry.example/{stage}-worker:c0ffee1\n"
                 "+        image: registry.example/{stage}-worker:a41c9e2\n"),
        "note": "Pins the last build that was healthy. Follow-up: bisect the release.",
    },
    "scale_pool": {
        "title": "Autoscale {value} on consumer lag",
        "path": "deploy/k8s/consumers-scaledobject.yaml",
        "diff": ("@@ spec\n"
                 "-  maxReplicaCount: 12\n"
                 "+  maxReplicaCount: 24\n"
                 "+  triggers:\n"
                 "+    - type: kafka\n"
                 "+      metadata: {{consumerGroup: ingest, lagThreshold: \"500\"}}\n"
                 "+  # node pool: {value}\n"),
        "note": "Doubles the ceiling and scales on lag instead of CPU, so the next "
                "spike is absorbed without a page. Revisit the number after one peak.",
    },
    "backfill_after_window": {
        "title": "Silence {value} alerts and queue a replay",
        "path": "ops/alertmanager-silence-and-replay.yaml",
        "diff": ("+silence:\n"
                 "+  matchers: [{{source: {value}}}]\n"
                 "+  duration: 4h\n"
                 "+replay:\n"
                 "+  source: {value}\n"
                 "+  from: incident_start\n"
                 "+  when: provider_healthy\n"),
        "note": "A provider maintenance window is not ours to fix. Silence, then replay "
                "the missed batches so attribution is complete.",
    },
    "isolate_brand": {
        "title": "Give {value} its own consumer group and quota",
        "path": "deploy/ingest/tenant-quotas.yaml",
        "diff": ("+- brand: {value}\n"
                 "+  consumerGroup: ingest-isolated\n"
                 "+  maxBatchesPerMinute: 120\n"),
        "note": "One brand's burst no longer shares capacity with everyone else.",
    },
    "schema_mapping": {
        "title": "Map {value} and replay the dead-letter queue",
        "path": "ingest/mappings/store_orders.yaml",
        "diff": ("+version: {value}\n"
                 "+fields:\n"
                 "+  total_price: total_price_set.shop_money.amount\n"
                 "+replayDeadLetter: true\n"),
        "note": "Accepts the new field layout alongside the old one; replays the "
                "batches that failed to parse.",
    },
}


def build(kind: str, stage: str, value: str | None) -> dict:
    t = _TEMPLATES[kind]
    fill = {"stage": stage, "value": value}
    return {"title": t["title"].format(**fill), "path": t["path"].format(**fill),
            "diff": t["diff"].format(**fill), "note": t["note"].format(**fill),
            "status": "draft: not opened, not applied"}
