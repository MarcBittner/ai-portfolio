import json

from refslip import count, grade, seeds


def stored():
    return json.loads((grade.DATA / "count.json").read_text())


def test_fifty_counted_plates_give_the_same_numbers_again():
    assert count.check(grade.settings()) == stored()["check"]


def test_the_stored_count_says_its_seeds_date_and_settings():
    result = stored()
    assert result["seeds"] == [seeds.COUNTED.start, seeds.COUNTED.stop - 1]
    assert result["date"] and result["options"] == grade.settings()
    assert result["counted"] + result["set_aside"] == len(seeds.COUNTED)
