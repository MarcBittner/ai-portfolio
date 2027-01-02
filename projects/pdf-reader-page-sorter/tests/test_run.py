from pagesorter import counting, run


def test_two_tables_one_after_the_other_keep_their_own_headings():
    reading = {
        "legible": True,
        "blocks": [
            {"type": "table", "header": ["Cable", "Price"], "rows": [["Lead", "86"]]},
            {"type": "table", "header": ["Consumable", "Pack price"], "rows": [["Pad", "14"]]},
        ],
    }
    fact = {"row": "Pad", "col": "Pack price", "value": "14", "columns": ["Cable", "Price", "Consumable", "Pack price"]}
    assert counting.judge(fact, [run.markdown(reading)]) == "through"


def test_a_figure_that_is_not_in_the_file_is_refused():
    reading = {"legible": True, "blocks": [{"type": "text", "text": "The fee is 3,900."}]}
    assert "3900" in run.check(reading, "The fee is 3,400.")
    assert run.check(reading, None) is None


def test_a_total_that_does_not_add_up_is_refused():
    table = {"type": "table", "header": ["Item", "Fee"], "rows": [["A", "10"], ["B", "20"], ["Total", "40"]]}
    assert "total" in run.check({"legible": True, "blocks": [table]}, None)
    table["rows"][2] = ["Total", "30"]
    assert run.check({"legible": True, "blocks": [table]}, None) is None


def test_a_failing_page_goes_to_a_person_and_is_not_loaded():
    page = next(p for p in run.run("pages")["pages"] if p["id"] == "agreement-02-p3")
    assert page["to"] == "person" and page["sent"] and page["planted"] and page["refused"]
    assert {f["outcome"] for f in page["facts"]} == {"missing"}


def test_the_three_ways_send_what_they_say():
    every, documents, pages = (run.run(m) for m in run.MODES)
    assert every["sent"] == every["total"] == 60 and every["facts"] == 120
    assert pages["sent"] < documents["sent"] < every["sent"]
    assert pages["at_million"] == round(pages["sent"] / 60 * 10_000)


def test_every_mistake_of_the_sorting_is_counted_both_ways():
    free = run.run("free")
    truth = run.load("truth")
    needed = sum(p["right"] == "ai" for pages in truth.values() for p in pages)
    assert free["missed_ai"] == needed and free["needless_ai"] == 0
