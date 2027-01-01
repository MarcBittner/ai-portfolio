from truckentry import vin
from truckentry.forms import FIELDS
from truckentry.read import RECORDED, check_answer, key_of, letter_text, load_recorded, prompt_for


def test_check_digit_catches_a_slip_but_not_b_for_k():
    number = "1M8GDM9AXKP042788"  # a well known worked example of the sum
    assert vin.is_valid(number)
    assert not vin.is_valid(number[:11] + "9" + number[12:])
    twin = number[:9] + "B" + number[10:]
    assert number[9] == "K" and vin.is_valid(twin) and vin.same_weight("B", "2") and vin.same_weight("K", "S")


def test_fixed_forms_are_read_as_they_stand(world, readings):
    for item in world["past"]:
        if item["layout"] != "letter":
            assert readings[item["id"]]["values"] == item["says"], item["id"]
            assert readings[item["id"]]["likeness"] == 1


def test_a_new_form_gives_the_signed_date_as_start_date_without_any_error(world, readings):
    changed = [r for r in world["stream"] if r["layout"] == "C_new"]
    assert changed
    for item in changed:
        got = readings[item["id"]]
        assert got["values"]["start_date"] == item["received"]
        assert {f: got["values"][f] for f in FIELDS if f != "start_date"} == {
            f: item["says"][f] for f in FIELDS if f != "start_date"}
        assert got["likeness"] < 0.85


def test_every_letter_has_a_recorded_answer_to_its_own_prompt(world, folder):
    recorded = load_recorded()
    keys = {key_of(prompt_for(letter_text(folder / f"{r['id']}.pdf")[0]))
            for r in world["past"] + world["stream"] if r["layout"] == "letter"}
    assert keys == set(recorded), f"run python -m truckentry.record to write {RECORDED.name}"
    assert all(key_of(e["prompt"]) == k for k, e in recorded.items())


def test_code_rejects_words_that_are_not_in_the_letter():
    text = "Please insure it for $50,000."
    answer = '{"value": {"value": 60000, "quote": "insure it for $60,000"}, "make": {"value": "Ostrel", "quote": ""}}'
    values, _, unproven = check_answer(text, answer)
    assert values["value"] == 60000 and "value" in unproven and "make" in unproven
    assert check_answer(text, '{"value": {"value": 50000, "quote": "insure it for $50,000"}}')[2] == []
    assert check_answer(text, "I could not read it")[2] == list(FIELDS)
