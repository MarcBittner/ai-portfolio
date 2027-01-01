"""The trace follows what was built in, not the date."""

from hotjoint import records, trace

HEAD = {
    "items": "Item Number,Description,Manufacturer,Manufacturer Part Number,Role\n"
    "W-1,Spring washer,Maker One,A1,first\nW-2,Spring washer,Maker Two,B2,second\n",
    "work_orders": "Work Order,Serial Number,Build Date,Station,Status\n",
    "issues": "Work Order,Item Number,Lot,Quantity\n",
    "scans": "Serial Number,Item Number,Lot\n",
    "spares": "Sales Order,Ship Date,Serial Number,Item Number,Lot,Quantity\n",
    "readings": "Serial Number,Check Date,Load Percent,Above Neighbours C\n",
}


def small(**rows):
    return records.load({name: head + rows.get(name, "") for name, head in HEAD.items()})


def case():
    return small(
        work_orders="WO1,S1,2026-01-05,1,customer\nWO2,S2,2026-09-01,3,customer\n"
        "WO3,S3,2026-09-02,1,ready\nWO4,S4,2026-09-08,2,building\nWO4,S5,2026-09-08,2,building\n"
        "WO5,S6,2026-09-09,2,customer\nWO5,S7,2026-09-09,2,customer\nWO6,S8,2026-09-10,4,customer\n",
        issues="WO1,W-1,A-1,18\nWO2,W-2,B-1,18\nWO3,W-1,A-1,18\nWO4,W-1,A-1,18\nWO4,W-2,B-1,18\n"
        "WO5,W-1,A-1,18\nWO5,W-2,B-1,18\nWO6,W-2,B-1,18\n",
        scans="S6,W-2,B-1\nS7,W-1,A-1\n",
        spares="SO1,2026-10-01,S1,W-2,B-1,18\n",
    )


def test_mixed_work_order_without_a_note_is_may_have_it():
    hits = trace.washer(case())
    assert {s for s, h in hits.items() if h == "may"} == {"S4", "S5"}


def test_note_in_a_mixed_work_order_settles_it():
    hits = trace.washer(case())
    assert hits["S6"] == "built" and "S7" not in hits


def test_spare_kit_carries_it_into_an_older_cabinet():
    assert trace.washer(case())["S1"] == "kit"


def test_count_by_build_date_is_wrong_both_ways():
    # By date: everything from the first day the second washer was issued (S2 on).
    assert trace.by_date(case(), reported="S2") == {"opened_for_nothing": 2, "missed": 1}
