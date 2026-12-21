from triage import rates
from triage.memory import MemoryStore
from triage.payouts import FlakyGateway, PayoutService
from triage.report import run_stage
from triage.store import SqliteStore


def svc(max_attempts=4):
    return PayoutService(FlakyGateway(), sleep=lambda _s: None, max_attempts=max_attempts)


def test_stages_agree_and_query_counts_fall():
    s = SqliteStore()
    naive, indexed, single = (run_stage(s, n) for n in ("naive", "indexed", "single"))
    assert naive.rows == indexed.rows == single.rows
    assert naive.queries == indexed.queries == 121
    assert single.queries == 1


def test_index_toggles_with_stage():
    s = SqliteStore()
    run_stage(s, "naive")
    assert not s.has_index()
    run_stage(s, "indexed")
    assert s.has_index()


def test_second_adapter_gives_same_totals():
    s = SqliteStore()
    m = MemoryStore(s.partners(), s.all_events())
    assert run_stage(m, "single").rows == run_stage(s, "single").rows


def test_bisect_matches_scan_with_fewer_comparisons():
    s = SqliteStore()
    r, ev = s.rates(), s.all_events()[:2000]
    scan, fast = rates.commission_scan(r, ev), rates.commission_bisect(r, ev)
    assert scan[0] == fast[0]
    assert fast[1] * 5 < scan[1]


def test_retry_then_paid():
    o = svc().submit("k-123", 500, fail_first=2)
    assert (o.status, o.attempts) == ("paid", 3)


def test_same_key_pays_once():
    p = svc()
    a, b = p.submit("k-123", 500), p.submit("k-123", 500)
    assert (a.replayed, b.replayed) == (False, True)
    assert p.gateway.sent == ["k-123"]


def test_dead_letter_after_max_attempts_and_can_retry_later():
    p = svc(max_attempts=2)
    assert p.submit("k-9999", 500, fail_first=5).status == "dead-letter"
    assert p.dead_letter == ["k-9999"]
    assert p.submit("k-9999", 500).status == "paid"
