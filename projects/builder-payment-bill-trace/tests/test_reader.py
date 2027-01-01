from paytrace import example, reader

PAPER = example.papers()[1]


def good_answer():
    return reader.read("bill", PAPER["text"]).fields


def model(*answers):
    calls = []

    def ask(kind, text, attempt, reason):
        calls.append((attempt, reason))
        return answers[min(attempt, len(answers)) - 1], 1.0

    return ask, calls


def test_recorded_reading_passes_the_check():
    r = reader.read("bill", PAPER["text"])
    assert r.attempts == 1 and r.fields["total"]["value"] == "24000.00"


def test_a_quote_that_is_not_in_the_paper_is_read_again_with_the_reason():
    bad = good_answer()
    bad["total"]["words"] = "$24,000.01"
    ask, calls = model(bad, good_answer())
    r = reader.read("bill", PAPER["text"], ask)
    assert r.fields and r.attempts == 2 and "not in the paper" in calls[1][1]


def test_there_is_never_a_third_reading():
    bad = good_answer()
    bad["lines"] = bad["lines"][:1]
    ask, calls = model(bad, bad, good_answer())
    r = reader.read("bill", PAPER["text"], ask)
    assert r.fields is None and len(calls) == 2 and "do not add up" in r.reason


def test_a_value_that_is_not_what_the_words_say_is_refused():
    bad = good_answer()
    bad["total"]["value"] = "42000.00"
    ask, _ = model(bad, bad)
    assert reader.read("bill", PAPER["text"], ask).fields is None


def test_scanned_letter_o_is_read_as_zero():
    assert reader._amount_in("6650.00", "$6,65O.OO")
    assert reader._date_in("2026-02-16", "16 Feb 2O26")


def test_the_sentence_inside_a_bill_reaches_no_field():
    sent = next(p for p in example.papers() if p["id"] == "bill-plumbing")
    assert "Pay at once" not in str(reader.read("bill", sent["text"]).fields)
