import itertools

from helpers import code, lists, row, together

from shelfcheck.engine import run
from shelfcheck.read import read, valid_barcode

MASK = "MASK O2 SIMPLE {} 7FT LATEX FREE"


def test_seven_feet_and_two_point_one_metres_are_the_same_but_15_and_22_mm_are_not():
    same = run(lists([row("A1", "TUBING O2 7FT STERILE LATEX FREE")], [row("B1", "O2 TBG 2.1M STER LF")]))
    assert together(same) == {frozenset({"A1", "B1"})}
    apart = run(lists([row("A1", "ADAPTER ELBOW 15MM STERILE")], [row("B1", "ELBOW ADPT 22MM STER")]))
    assert together(apart) == set() and apart["questions"] == []


def test_a_childs_mask_never_joins_an_adults_also_not_by_way_of_a_third_line():
    result = run(lists([row("A1", MASK.format("ADULT"), barcode=code(1))],
                       [row("B1", "O2 MSK SMPL 2.1M LF", barcode=code(1))],
                       [row("C1", "Oxygen mask, child, 7 ft, latex free", barcode=code(1))]))
    assert together(result) == set()
    [question] = result["questions"]
    assert question["type"] == "group" and len(question["lines"]) == 3
    for option in question["options"]:
        after = run(lists([row("A1", MASK.format("ADULT"), barcode=code(1))],
                          [row("B1", "O2 MSK SMPL 2.1M LF", barcode=code(1))],
                          [row("C1", "Oxygen mask, child, 7 ft, latex free", barcode=code(1))]),
                    {question["key"]: option["id"]})
        assert not any({"A1", "C1"} <= group for group in together(after))


def test_a_property_only_one_line_names_makes_a_question():
    result = run(lists([row("A1", MASK.format("ADULT"))], [row("B1", "O2 MSK SMPL ADLT 2.1M")]))
    assert together(result) == set()
    [question] = result["questions"]
    assert question["type"] == "pair"
    assert any("latex" in text for text in question["unsaid"])


def test_disagreeing_case_sizes_are_asked_and_stay_out_of_the_dollars():
    data = lists([row("A1", MASK.format("ADULT"), barcode=code(2), shelf=5000)],
                 [row("B1", "O2 MSK SMPL ADLT 2.1M LF 50/CS", unit="CS", pack="10", barcode=code(2), price="100.00",
                      used=26)])
    before = run(data)
    [question] = [q for q in before["questions"] if q["type"] == "size"]
    assert [o["id"] for o in question["options"]] == ["s10", "s50", "cannot"]
    assert before["can_wait"] == 0 and before["left_out"] == 1
    assert run(data, {question["key"]: "s50"})["can_wait"] > 0


def test_a_case_without_any_size_is_counted_not_guessed():
    result = run(lists(b=[row("B1", "O2 MSK SMPL ADLT 2.1M LF", unit="CS", price="100.00")]))
    assert result["left_out"] == 1 and result["purchase"] == 0


def test_a_price_off_by_a_case_is_a_question():
    result = run(lists([row("A1", MASK.format("ADULT"), barcode=code(3), price="2.00")],
                       [row("B1", "O2 MSK SMPL ADLT 2.1M LF", barcode=code(3), price="101.00")]))
    [question] = result["questions"]
    assert question["type"] == "size" and [o["id"] for o in question["options"]][:2] == ["s1", "s50"]


def test_relabel_record_is_proof_and_a_wrong_last_digit_is_no_barcode():
    old, own = code(4), code(5)
    data = lists([row("A1", "MASK AEROSOL ADULT", barcode=old)], [row("B1", "AERO MSK", barcode=own)])
    assert together(run(data)) == set()
    relabel = [{"firm": "b", "old_barcode": old, "new_barcode": own}]
    assert together(run(data, relabel=relabel)) == {frozenset({"A1", "B1"})}
    wrong = old[:-1] + str((int(old[-1]) + 1) % 10)
    assert valid_barcode(old) and not valid_barcode(wrong)
    assert together(run(lists([row("A1", "MASK AEROSOL ADULT", barcode=wrong)],
                              [row("B1", "AERO MSK", barcode=wrong)]))) == set()


def test_cases_and_pieces_give_the_same_dollars():
    own = row("A1", MASK.format("ADULT"), barcode=code(6), shelf=3000)
    pieces = run(lists([own], [row("B1", MASK.format("ADULT"), barcode=code(6), price="2.00", used=1300, shelf=100)]))
    cases = run(lists([own], [row("B1", MASK.format("ADULT"), unit="CS", pack="50", barcode=code(6), price="100.00",
                                  used=26, shelf=2)]))
    assert pieces["can_wait"] == cases["can_wait"] > 0 and pieces["purchase"] == cases["purchase"]


def test_the_sum_shown_for_a_product():
    # Firm b uses 1300 pieces in 13 weeks: it wants 800, has 100, and 700 of them lie at our firm.
    result = run(lists([row("A1", MASK.format("ADULT"), barcode=code(7), shelf=3000, used=1300)],
                       [row("B1", MASK.format("ADULT"), barcode=code(7), shelf=100, used=1300, price="3.00")]))
    assert result["can_wait"] == 700 * 300 and result["up_to"] == 700 * 300


def test_pieces_to_spare_are_used_once_dearest_first_and_never_below_zero():
    # Our firm has 100 to spare; two firms are each short 800. Only 100 pieces can wait, at the dearer price.
    result = run(lists([row("A1", MASK.format("ADULT"), barcode=code(8), shelf=900)],
                       [row("B1", MASK.format("ADULT"), barcode=code(8), price="3.00")],
                       [row("C1", "Oxygen mask, adult, 7 ft, latex free", barcode=code(8), price="2.50")]))
    assert result["can_wait"] == 100 * 300


def small_world():
    return lists(
        [row("A1", MASK.format("ADULT"), shelf=4000), row("A2", "ADAPTER ELBOW 15MM STERILE", shelf=10)],
        [row("B1", "O2 MSK SMPL ADLT 2.1M", price="2.10"), row("B2", "ELBOW ADPT 15MM", shelf=9000)],
        [row("C1", "Oxygen mask, adult, latex free", price="1.90"),
         row("C2", "Elbow connector, 15 mm, sterile, disposable", unit="BX", pack="10", price="25.00", used=90)])


def all_answers(questions):
    choices = [[(q["key"], o["id"]) for o in q["options"]] for q in questions]
    return [dict(combo) for combo in itertools.product(*choices)]


def test_range_equals_trying_every_combination():
    start = run(small_world())
    assert len(start["questions"]) >= 3
    sums = []
    for answers in all_answers(start["questions"]):
        try:
            sums.append(run(small_world(), answers)["can_wait"])
        except ValueError:
            continue
    assert (start["can_wait"], start["up_to"]) == (min(sums), max(sums))
    assert start["up_to"] > start["can_wait"] >= 0


def test_no_answer_leaves_the_range_and_order_and_take_back_do_not_matter():
    start = run(small_world())
    picks = [(q["key"], q["options"][0]["id"]) for q in start["questions"] if q["options"][0]["allowed"]]
    first = run(small_world(), dict(picks[:1]))
    for k in range(1, len(picks) + 1):
        now = run(small_world(), dict(picks[:k]))
        assert 0 <= start["can_wait"] <= now["can_wait"] <= now["up_to"] <= start["up_to"]
        turned = run(small_world(), dict(reversed(picks[:k])))
        assert (now["can_wait"], now["up_to"]) == (turned["can_wait"], turned["up_to"])
    again = run(small_world(), dict(picks[:1]))
    assert again == first
    assert run(small_world(), {})["can_wait"] == start["can_wait"]


def test_a_pair_turned_around_gives_the_same_result():
    one, two = "MASK O2 SIMPLE ADULT 7FT LATEX FREE", "O2 MSK SMPL ADLT 2.1M"  # the second is silent on latex
    x = run(lists([row("A1", one, shelf=3000)], [row("B1", two)]))
    y = run(lists([row("B1", two)], [row("A1", one, shelf=3000)]))
    assert (x["can_wait"], x["up_to"], together(x)) == (y["can_wait"], y["up_to"], together(y))


def test_unknown_question_and_unknown_answer_are_refused():
    for bad in ({"pair:nope": "same"}, {run(small_world())["questions"][0]["key"]: "maybe"}):
        try:
            run(small_world(), bad)
        except ValueError:
            continue
        raise AssertionError(bad)


def test_reading_a_description():
    got = read("Breathing circuit, child, tube 6 ft, 22 mm, no filter, latex-free, single use")
    assert (got["kind"], got["size"], got["connector"], got["filter"], got["latex"], got["use"]) == (
        "circuit", "child", 22, False, False, "single")
