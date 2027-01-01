from citygate import answer, cut, ground


def section(cities, city, number):
    return next(s for s in cities[city].sections if s["id"] == number and not s["superseded"])


def test_forty_word_pieces_cut_the_table_and_keeping_tables_whole_does_not(cities):
    text = section(cities, "harbor", "5.2")["text"]
    assert cut.table_was_cut(text, cut.cut_section(text, "words40", False))
    assert not cut.table_was_cut(text, cut.cut_section(text, "words40", True))
    assert not cut.table_was_cut(text, cut.cut_section(text, "section", False))


def test_the_forty_word_cut_leaves_the_rows_without_their_header_line(cities):
    pieces = cut.cut_section(section(cities, "harbor", "5.2")["text"], "words40", False)
    rows = next(p for p in pieces if "| H-1 |" in p)
    assert "Front yard" not in rows and any("Front yard" in p for p in pieces if p != rows)


def test_an_amended_section_supersedes_the_old_text(cities):
    both = [s for s in cities["tessmere"].sections if s["id"] == "4.3"]
    assert [s["superseded"] for s in both] == [True, False]
    assert both[1]["amended"] == "March 2026"


def test_a_district_the_city_does_not_have_is_refused(cities):
    result = answer.find_evidence("What is the height limit in district Z-9?", cities["harbor"], [], [], 2)
    assert result == {"refused": "Harbor has no district Z-9."}


def test_a_blocked_topic_is_refused(cities):
    result = answer.find_evidence("Will my variance be approved?", cities["quillmoor"], [], [], 2)
    assert "may not answer" in result["refused"]


def test_a_quote_from_elsewhere_and_an_invented_number_fail_the_check():
    text = "5.3 Height\nIn district H-2 no building may be taller than 40 feet."
    assert ground.problems("It is 40 feet.", "no building may be taller than 40 feet", text, ["H-2"]) == []
    assert ground.problems("It is 45 feet.", "no building may be taller than 40 feet", text, ["H-2"])
    assert ground.problems("It is 40 feet.", "buildings may be 40 feet tall", text, ["H-2"])
    assert ground.problems("It is 40 feet.", "", text, ["H-2"])


def test_the_askers_own_lot_number_is_not_a_claim_about_the_code():
    text = "5.2 Required yards\n| District | Front yard |\n| W | 35 |"
    assert ground.problems("On lot 14 the front yard is 35 feet.", "| W | 35 |", text, ["W"]) == []
    assert ground.problems("On lot 14 the front yard is 14 feet.", "| W | 35 |", text, ["W"])
