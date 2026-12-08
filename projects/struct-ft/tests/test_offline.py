import pytest

from structft import docs, offline
from structft.schemas import validate


def test_clean_extractor_recovers_every_gold_record():
    for d in docs.generate(240, 7, dup_rate=0):
        assert offline.clean(d["kind"], d["text"]) == d["gold"], d["id"]


def test_first_attempt_is_deterministic():
    d = docs.generate(10, 5)[4]
    assert offline.first_attempt(d["kind"], d["text"]) == offline.first_attempt(
        d["kind"], d["text"])


def test_fault_mix_has_clean_faulty_and_silent_outputs():
    ds = docs.generate(240, 7, dup_rate=0)
    outs = [(d, offline.first_attempt(d["kind"], d["text"])) for d in ds]
    clean = sum(o == d["gold"] for d, o in outs)
    invalid = sum(bool(validate(d["kind"], o)) for d, o in outs)
    silent = sum(o != d["gold"] and not validate(d["kind"], o) for d, o in outs)
    assert clean > 60 and invalid > 60 and silent > 10


@pytest.mark.parametrize("kind", ["invoice", "ticket", "job"])
def test_repair_touches_only_named_fields_up_to_capacity(kind):
    d = next(x for x in docs.generate(60, 7, dup_rate=0) if x["kind"] == kind)
    good = offline.clean(kind, d["text"])
    keys = list(good)[:3]
    broken = {k: "BROKEN" for k in keys}
    prev = {**good, **broken}
    errs = [{"path": k, "message": "x", "keyword": "type"} for k in keys]
    out = offline.repair(kind, d["text"], prev, errs)
    fixed = [k for k in keys if out[k] == good[k]]
    assert len(fixed) == offline.REPAIR_CAPACITY
    assert [k for k in keys if out[k] == "BROKEN"] == keys[offline.REPAIR_CAPACITY:]


def test_unknown_template_yields_empty_object():
    assert offline.clean("invoice", "hello world") == {}
