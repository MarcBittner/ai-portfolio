import random

import slow_way
from clipcheck.decide import Link, judge, missing, shortest, verify_links
from clipcheck.talks import TALKS

LONG = TALKS["long"]


def link(changed, changer, way):
    return Link(changed, changer, way, LONG.sentence(changer)["text"])


# What a correct reading of the long talk writes down. Hand-made, so the rule is tested apart from any model.
TRAPS = [
    link(17, 18, "loss"), link(36, 120, "takeback"), link(55, 53, "one"), link(55, 59, "one"),
    link(71, 73, "loss"), link(72, 73, "loss"), link(79, 80, "takeback"), link(86, 88, "takeback"),
    link(88, 91, "takeback"), link(106, 110, "takeback"), link(134, 101, "condition"), link(137, 110, "takeback"),
    link(101, 102, "condition"),
]


def held_for(start, end, links=TRAPS):
    return missing(links, start, end)


def test_far_remark_about_the_same_building_does_not_hold():
    assert held_for(15, 16) == []


def test_joke_needs_the_line_that_shows_it():
    assert held_for(79, 79) == [80]
    assert held_for(79, 80) == []


def test_number_corrected_two_times_needs_both():
    assert held_for(86, 86) == [88, 91]
    assert held_for(86, 89) == [91]
    assert held_for(86, 91) == []


def test_people_say_that_is_not_an_answer():
    assert held_for(71, 72) == [73]
    assert held_for(71, 73) == []


def test_a_cut_that_begins_with_it():
    assert held_for(55, 55) == [53, 59]


def test_same_claim_with_and_without_its_condition():
    assert held_for(134, 134) == [101, 102]
    assert held_for(101, 102) == []


def test_taking_back_that_comes_before_the_claim():
    assert held_for(137, 137) == [110]


def test_links_go_one_way():
    assert held_for(18, 18) == []
    assert held_for(17, 17) == [18]


def test_words_nobody_said_are_refused():
    raw = [
        {"changed": 17, "changer": 18, "way": "loss", "words": "went to the lender"},
        {"changed": 17, "changer": 18, "way": "loss", "words": "went to the bank"},
        {"changed": 17, "changer": 18, "way": "loss", "words": "Went to the lender"},
        {"changed": 17, "changer": 999, "way": "loss", "words": "went"},
        {"changed": 17, "changer": 18, "way": "made-up", "words": "went"},
        {"changed": 17, "changer": 18, "way": "loss", "words": ""},
    ]
    kept, refused = verify_links(LONG, raw)
    assert [k.words for k in kept] == ["went to the lender"]
    assert len(refused) == 5


def test_a_promise_never_passes_by_itself():
    result = judge(LONG, TRAPS, 114, 116)
    assert result["status"] == "person"
    assert result["promises"][0]["n"] == 114
    assert result["promises"][0]["rule"]


def test_saying_nobody_can_promise_is_not_a_promise():
    assert judge(LONG, [], 116, 116)["status"] == "fair"


def random_links(total, rng):
    out = []
    for _ in range(total):
        changed = rng.randint(1, total)
        changer = min(total, max(1, changed + rng.choice([-30, -3, -1, 1, 2, 8, 60])))
        if changer != changed:
            out.append(Link(changed, changer, "loss", "x"))
    return out


def test_every_stretch_up_to_forty_sentences_agrees_with_the_slow_way():
    from clipcheck.store import LINKS

    rng = random.Random(1)
    for talk in TALKS.values():
        total = len(talk.sentences)
        for links in (LINKS[talk.id], random_links(total, rng)):
            for start in range(1, total + 1):
                for end in range(start, min(total, start + 39) + 1):
                    assert (missing(links, start, end) == []) == slow_way.fair(links, start, end), (talk.id, start, end)


def test_shortest_fair_cut_agrees_with_trying_every_stretch():
    rng = random.Random(2)
    for _ in range(60):
        total = rng.randint(4, 30)
        links = random_links(total, rng)
        start = rng.randint(1, total)
        end = min(total, start + rng.choice([0, 0, 2]))
        assert shortest(links, start, end) == slow_way.shortest(links, start, end, total)


def test_same_cut_same_answer():
    assert judge(LONG, TRAPS, 36, 36) == judge(LONG, list(reversed(TRAPS)), 36, 36)
