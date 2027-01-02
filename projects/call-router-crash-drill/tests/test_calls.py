from crashdrill import calls


def test_the_saved_list_is_what_the_seed_draws():
    today, interpreters = calls.load("today")
    assert today == [c for c in calls.make_calls() if c["set"] == 1]
    assert interpreters == calls.make_interpreters()


def test_a_smaller_load_is_a_true_part_of_a_larger_one():
    one, two, three = (calls.load(n)[0] for n in ("today", "twice", "three"))
    assert (len(one), len(two), len(three)) == (230, 460, 690)
    assert all(c in two for c in one) and all(c in three for c in two)


def test_eight_languages_one_common_two_rare():
    three = calls.load("three")[0]
    share = {lang: sum(c["lang"] == lang for c in three) / len(three) for lang in {c["lang"] for c in three}}
    assert len(share) == 8 and share["Spanish"] > 0.45
    assert share["Haitian Creole"] < 0.06 and share["Somali"] < 0.06
    people = calls.load("today")[1]
    assert len(people) == 60 and all(1 <= len(p["langs"]) <= 3 for p in people)
