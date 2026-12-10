import pytest

from credit_alerts.data import CRASH_AT, FEED
from credit_alerts.evaluate import evaluate
from credit_alerts.pipeline import (
    Crash,
    Pipeline,
    alert_key,
    fingerprint,
    invalid,
    normalize,
    reconcile,
)

IDS = {e["event_id"] for e in FEED}


def run(mode="keyed", crash=False):
    p = Pipeline(mode)
    if crash:
        with pytest.raises(Crash):
            p.process(FEED, crash_at=CRASH_AT)
        p.resume(FEED)
    else:
        p.process(FEED)
    return p


def test_normalize_spellings():
    assert normalize("Northwind Bank, N.A.") == normalize("NORTHWIND BANK NA") == "northwind bank"
    assert normalize("88 Bay Rd, Mobile AL") == normalize("88 Bay Road, Mobile, AL")
    assert normalize("Harbor Auto Finance LLC") == "harbor auto finance"


def test_invalid_reasons():
    by_id = {e["event_id"]: e for e in FEED}
    assert "unknown consumer" in invalid(by_id["c-3003"])
    assert "no creditor" in invalid(by_id["b-2004"])
    assert "after today" in invalid(by_id["c-3005"])
    assert invalid(by_id["a-1001"]) is None


def test_clean_run_counts():
    r = reconcile(run(), IDS)
    assert r["ok"] and r["alerts"] == 8 and r["notifications"] == 8
    assert r["by_disposition"] == {"posted": 8, "merged": 5, "redelivery": 3, "suppressed": 1, "held": 3, "interrupted": 0}


def test_three_bureaus_one_alert():
    p = run()
    a = p.alerts[alert_key(fingerprint(FEED[0]))]
    assert sorted(a["sources"]) == ["bureau-a", "bureau-b", "bureau-c"]
    assert sum(1 for n in p.outbox if n["alert_id"] == a["alert_id"]) == 1


def test_different_date_is_a_different_inquiry():
    p = run()
    assert alert_key(fingerprint(FEED[13])) != alert_key(fingerprint(FEED[0]))
    assert alert_key(fingerprint(FEED[13])) in p.alerts


@pytest.mark.parametrize("mode", ["keyed", "naive"])
def test_replay_is_idempotent(mode):
    p = run(mode)
    before = (len(p.alerts), len(p.outbox))
    p.process(FEED, label="replay")
    assert (len(p.alerts), len(p.outbox)) == before
    assert reconcile(p, IDS)["ok"]


def test_keyed_crash_resume_posts_once():
    p = run("keyed", crash=True)
    r = reconcile(p, IDS)
    assert r["ok"] and r["alerts"] == 8 and r["by_disposition"]["interrupted"] == 1
    retry = [d for d in p.deliveries if d["event_id"] == FEED[CRASH_AT]["event_id"]]
    assert [d["disposition"] for d in retry] == ["interrupted", "posted"]
    assert "not posted again" in retry[1]["why"]


def test_naive_crash_double_posts_and_report_fails():
    r = reconcile(run("naive", crash=True), IDS)
    assert r["alerts"] == 9 and r["notifications"] == 9 and not r["ok"]
    assert {c["id"] for c in r["checks"] if not c["ok"]} == {"one_alert_per_fact", "one_notice_per_fact"}


def test_mid_crash_report_flags_unresolved():
    p = Pipeline()
    with pytest.raises(Crash):
        p.process(FEED, crash_at=CRASH_AT)
    r = reconcile(p, IDS)
    assert not r["ok"] and p.crashed


def test_bad_mode():
    with pytest.raises(ValueError):
        Pipeline("other")


def test_eval_gate():
    assert evaluate()["gate"] is True
