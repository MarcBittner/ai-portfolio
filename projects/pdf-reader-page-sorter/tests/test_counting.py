from pagesorter import counting

HEADER = ["Device", "Day", "Night"]
FACT = {"row": "Pump", "col": "Night", "value": "30", "columns": HEADER}
PROSE = {"row": "urgent fault", "col": "response time", "value": "4 hours", "columns": None}


def judge(text, fact=FACT):
    return counting.judge(fact, [text])


def test_value_with_row_and_column_has_come_through():
    assert judge("Device Day Night\nPump 12 30") == "through"
    assert judge("| Device | Day | Night |\n| Pump | 12 | 30 |") == "through"


def test_value_under_the_wrong_column_is_wrong_and_not_missing():
    # the empty Day cell vanished in plain text, so 30 is read as the Day figure
    assert judge("Device Day Night\nPump 30") == "wrong"
    assert judge("| Device | Day | Night |\n| Pump | 30 | |") == "wrong"


def test_another_figure_in_the_right_place_is_wrong():
    assert judge("| Device | Day | Night |\n| Pump | 12 | 38 |") == "wrong"


def test_value_without_its_column_name_is_missing():
    assert judge("Pump 12 30") == "missing"
    assert judge("nothing here") == "missing"


def test_row_and_column_in_different_pieces_is_missing():
    assert counting.judge(FACT, ["Device Day Night", "Pump 12 30"]) == "missing"


def test_prose_fact_needs_its_sentence():
    assert judge("For an urgent fault the\nresponse time is 4 hours.", PROSE) == "through"
    assert judge("For an urgent fault the response time is 8 hours.", PROSE) == "wrong"
    assert judge("For an urgent fault the response\ntime is set out below.", PROSE) == "missing"


def test_pieces_are_cut_at_about_300_tokens_and_never_inside_a_line():
    text = "\n".join(f"Row {i} 100 200" for i in range(200))
    pieces = counting.cut(text)
    assert len(pieces) > 1 and all(counting.tokens(p) <= 300 for p in pieces)
    assert "\n".join(pieces) == text
