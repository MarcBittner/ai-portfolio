"""Wrong-on-purpose proposals; each must be refused by the replay guard."""

BAD_PROPOSALS = [
    {"id": "avg-shards", "pipeline": "GAMEPLAY_EVENTS",
     "label": "Size the stream for the daily average",
     "proposal": {"shards": 12, "flush_s": 60, "interval_min": 1, "size": "MEDIUM",
                  "debug_keep": 1.0}},
    {"id": "slow-flush", "pipeline": "AD_REVENUE_EVENTS",
     "label": "Flush every 15 minutes to cut file count",
     "proposal": {"shards": 12, "flush_s": 900, "interval_min": 5, "size": "XSMALL",
                  "debug_keep": 1.0}},
    {"id": "sample-revenue", "pipeline": "AD_REVENUE_EVENTS",
     "label": "Sample ad and purchase events at 25%",
     "proposal": {"shards": 12, "flush_s": 60, "interval_min": 5, "size": "XSMALL",
                  "debug_keep": 0.25}},
    {"id": "zero-shards", "pipeline": "STORE_RECEIPTS",
     "label": "Zero shards",
     "proposal": {"shards": 0, "flush_s": 60, "interval_min": 1, "size": "XSMALL",
                  "debug_keep": 1.0}},
]

EXPECTED = {"GAMEPLAY_EVENTS": "change", "AD_REVENUE_EVENTS": "change",
            "STORE_RECEIPTS": "leave"}
