from releaseplan.contract import breaks

READS = {
    "GET /order": {
        "total": "number",
        "note": "string?",
        "address.street": "string",
        "lines[].kind": {"one_of": ["item", "fee"], "unknown": "crash"},
        "lines[].badge": {"one_of": ["new"], "unknown": "skip"},
    }
}
GOOD = {
    "total": 12.5, "note": "ring twice", "address": {"street": "Elm 4"},
    "lines": [{"kind": "item", "badge": "new"}, {"kind": "fee", "badge": "new"}],
}


def problems(after, endpoint="GET /order", before=GOOD):
    return [p["path"] for p in breaks(READS, endpoint, before, after)["problems"]]


def test_an_added_field_and_another_endpoint_break_nothing():
    assert problems(GOOD | {"currency": "USD"}) == []
    assert problems({}, "GET /other") == []


def test_removed_retyped_and_empty_fields():
    assert problems({k: v for k, v in GOOD.items() if k != "total"}) == ["total"]
    assert problems(GOOD | {"total": {"amount": 12.5}}) == ["total"]
    assert problems(GOOD | {"total": True}) == ["total"]
    assert problems(GOOD | {"total": None}) == ["total"]
    assert problems(GOOD | {"address": None}) == ["address.street"]


def test_optional_fields_may_be_null_or_gone_but_not_retyped():
    assert problems(GOOD | {"note": None}) == []
    assert problems({k: v for k, v in GOOD.items() if k != "note"}) == []
    assert problems(GOOD | {"note": 4}) == ["note"]


def test_a_new_value_breaks_only_the_reader_that_crashes_on_it():
    after = GOOD | {"lines": [{"kind": "item", "badge": "sale"}, {"kind": "tip", "badge": "new"}]}
    found = breaks(READS, "GET /order", GOOD, after)["problems"]
    assert [p["path"] for p in found] == ["lines[].kind"]
    assert "tip" in found[0]["why"]


def test_one_bad_row_in_a_list_is_enough():
    assert problems(GOOD | {"lines": [{"kind": "item", "badge": "new"}, {"badge": "new"}]}) == ["lines[].kind"]


def test_an_empty_list_proves_nothing_and_says_so():
    r = breaks(READS, "GET /order", GOOD, GOOD | {"lines": []})
    assert r["problems"] == [] and r["unproven"] == ["lines[].kind", "lines[].badge"]


def test_what_was_already_broken_is_not_blamed_on_the_change():
    old = GOOD | {"total": "12.50"}
    r = breaks(READS, "GET /order", old, old)
    assert r["problems"] == [] and r["already"] == ["total"]
