"""Offline eval: dispositions, crash and replay safety in both modes, and the text checks."""
from __future__ import annotations

import json
import sys

from credit_alerts import truth
from credit_alerts.data import CRASH_AT, FEED
from credit_alerts.pipeline import Crash, Pipeline, alert_key, fingerprint, reconcile
from credit_alerts.words import check_notice


def _crash_run(mode: str) -> Pipeline:
    p = Pipeline(mode)
    try:
        p.process(FEED, crash_at=CRASH_AT)
    except Crash:
        p.resume(FEED)
    return p


def evaluate() -> dict:
    p = Pipeline("keyed")
    p.process(FEED)
    got = [(d["event_id"], d["disposition"]) for d in p.deliveries]
    disp_ok = sum(a == b for a, b in zip(got, truth.DISPOSITIONS, strict=True))
    ids = {e["event_id"] for e in FEED}
    rep = reconcile(p, ids)
    nw = p.alerts[alert_key(fingerprint(FEED[0]))]
    before = (len(p.alerts), len(p.outbox))
    p.process(FEED, label="replay")
    replay = reconcile(p, ids)
    keyed = reconcile(_crash_run("keyed"), ids)
    naive = reconcile(_crash_run("naive"), ids)
    naive_failed = {c["id"] for c in naive["checks"] if not c["ok"]}
    alert = nw
    bad = [bool(check_notice(t, alert)) for t, _ in truth.BAD_NOTICES]
    good = not check_notice(truth.GOOD_NOTICE, alert)
    rows = {
        "dispositions_correct": f"{disp_ok}/{len(truth.DISPOSITIONS)}",
        "alerts_posted": rep["alerts"],
        "one_alert_three_bureaus": len(nw["sources"]) == truth.NORTHWIND_SOURCES,
        "clean_run_checks_pass": rep["ok"],
        "replay_posts_nothing_new": before == (len(p.alerts), len(p.outbox)) and replay["ok"],
        "keyed_crash_resume_safe": keyed["ok"] and keyed["alerts"] == truth.ALERTS,
        "naive_crash_double_posts": naive["alerts"] == truth.NAIVE_CRASH_ALERTS,
        "reconciliation_catches_it": naive_failed == truth.NAIVE_FAILED,
        "bad_notices_rejected": f"{sum(bad)}/{len(bad)}",
        "good_notice_accepted": good,
    }
    rows["gate"] = (disp_ok == len(truth.DISPOSITIONS) and rep["alerts"] == truth.ALERTS and all(bad) and good
                    and all(v for k, v in rows.items() if isinstance(v, bool)))
    return rows


if __name__ == "__main__":
    r = evaluate()
    print(json.dumps(r, indent=2))
    sys.exit(0 if r["gate"] else 1)
