from playback_triage.analysis import bad_kind, describe, find_incidents
from playback_triage.events import Store, generate, valid


def loaded():
    s = Store()
    s.ingest(generate())
    return s


def test_ingest_is_idempotent():
    s = Store()
    batch = generate()
    first = s.ingest(batch)
    again = s.ingest(batch)
    assert again["added"] == 0 and again["duplicates"] == len(batch)
    assert len(s.rows) == first["stored"] == 6000


def test_sample_has_duplicates_and_late_events():
    st = loaded().stats()
    assert st["received"] == 6200 and st["duplicates_dropped"] == 200 and st["late_accepted"] > 0


def test_rejects_malformed():
    s = Store()
    assert s.ingest([{"id": "x"}, {"id": "", "ts": 1}])["rejected"] == 2
    assert not valid({"id": "a", "ts": 1, "ttff_ms": -5, "rebuffer_ms": 0})


def test_finds_the_three_seeded_faults():
    incs = find_incidents(list(loaded().rows.values()))
    slices = [i["slice"] for i in incs]
    assert {"sdk": "2.3.0"} in slices
    assert {"edge": "fra-1", "rendition": "720p"} in slices
    assert {"platform": "ios", "codec": "hevc", "customer": "marketplace"} in slices
    assert len(incs) == 3


def test_suspect_change_and_remedy_class():
    by = {i["kind"]: i for i in find_incidents(list(loaded().rows.values()))}
    assert "2.3.0" in by["slow_first_frame"]["suspect_change"]["what"]
    assert "ladder" in by["rebuffering"]["suspect_change"]["what"]
    assert by["error"]["remedy"]["class"] == "focused"
    assert by["slow_first_frame"]["remedy"]["class"] == "durable"


def test_clean_fleet_has_no_incidents():
    rows = [e for e in generate() if bad_kind(e) is None]
    assert find_incidents(rows) == []


def test_describe_names_evidence():
    inc = find_incidents(list(loaded().rows.values()))[0]
    text = describe(inc)
    assert inc["kind"].replace("_", " ") in text and "p95" in text
