import logs
import pytest

from listingtracer.log import parse_log
from listingtracer.repair import RepairError, apply_actions
from listingtracer.trace import trace


def run(text, *actions):
    lines, _ = parse_log(logs.log(text))
    after, results = apply_actions(lines, list(actions))
    return trace(after, 300)["homes"][0], results


def shown(home):
    return {s["id"]: s["ver"] for s in home["surfaces"]}


def test_clearing_the_page_cache_changes_nothing_when_the_store_is_wrong():
    h, results = run(logs.LATE_AT_STORE, {"type": "evict", "home": "H1"})
    assert h["verdict"] == "wrong" and shown(h) == {"dashboard": 6, "search": 6, "page": 6}
    assert not results[-1]["fixed"] and "listing store" in results[-1]["message"]


def test_reindexing_first_copies_the_wrong_answer():
    h, _ = run(logs.LATE_AT_STORE, {"type": "reindex", "home": "H1"}, {"type": "refetch", "home": "H1"})
    assert shown(h) == {"dashboard": 7, "search": 6, "page": 6}


@pytest.mark.parametrize("text", [logs.LATE_AT_STORE, logs.LATE_AT_INDEX, logs.INDEX_FAILED, logs.STALE_FILL,
                                  logs.EVICT_FAILED, logs.NEVER_RECEIVED])
def test_the_plan_repairs_every_cause(text):
    h, results = run(text, {"type": "repair", "homes": ["H1"]})
    assert h["verdict"] == "right" and results[-1]["fixed"]


def test_the_old_message_undoes_the_repair_unless_older_versions_are_refused():
    fix = {"type": "repair", "homes": ["H1"]}
    broken, _ = run(logs.LATE_AT_STORE, fix, {"type": "redeliver", "home": "H1", "guard": False})
    held, results = run(logs.LATE_AT_STORE, fix, {"type": "redeliver", "home": "H1", "guard": True})
    assert broken["verdict"] == "wrong" and shown(broken)["dashboard"] == 6
    assert held["verdict"] == "right" and "refused" in results[-1]["message"]


def test_repairs_are_refused_when_they_cannot_be_right():
    with pytest.raises(RepairError, match="two different"):
        run(logs.SAME_VERSION_TWICE, {"type": "refetch", "home": "H1"})
    with pytest.raises(RepairError, match="two different"):
        run(logs.SAME_VERSION_TWICE, {"type": "repair", "homes": ["H1"]})
    with pytest.raises(RepairError, match="not in this log"):
        run(logs.INDEX_FAILED, {"type": "evict", "home": "H9"})
    with pytest.raises(RepairError, match="no older message"):
        run(logs.INDEX_FAILED, {"type": "redeliver", "home": "H1", "guard": False})


def test_repairing_twice_is_harmless():
    fix = {"type": "repair", "homes": ["H1"]}
    h, results = run(logs.LATE_AT_STORE, fix, fix)
    assert h["verdict"] == "right" and "Nothing to repair" in results[-1]["message"]
