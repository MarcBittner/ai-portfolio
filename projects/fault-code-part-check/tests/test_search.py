from faultpart import search, world


def test_other_serial_range_is_removed_before_any_ranking():
    w = world.build()
    for serial in w.machines:
        pages = search.applicable(w.pages, w.machines[serial], "engine")
        assert pages
        for page in pages:
            assert page.machine_type == w.machines[serial].machine_type
            assert page.serial_from <= w.machines[serial].number <= page.serial_to
            assert page.controller == "engine"


def test_bm25_puts_the_page_about_the_measured_value_first():
    w = world.build()
    pages = search.applicable(w.pages, w.machines["LD4-0547"], "engine")
    assert search.rank(pages, "charge air pressure failure type 3", 3)[0].page_id == "SM-LD4B-412"
