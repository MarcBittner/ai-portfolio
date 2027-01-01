import random

from helpers import ANSWERS, SETTINGS, dataset, is_, make_map, one_step, ticket

from replaygate.missed import find


def noisy(n=400, seed=5):
    """Institution logins (1 in 5) need another answer; every other field is noise."""
    r = random.Random(seed)
    out = []
    for i in range(n):
        inst = r.random() < .2
        out.append(ticket(i, "Login guide" if inst else "Reset link", day=i // 10,
                          sign_in="institution" if inst else "password",
                          country=r.choice("ABCDEFGH"), plan=r.choice(["free", "paid"])))
    return out


def test_finds_the_planted_exception_and_the_answer_agents_gave():
    d = dataset(noisy())
    got = find(d, make_map(one_step()), ANSWERS, SETTINGS)
    best = got["held"][0]
    assert best["step"]["when"] == [{"field": "sign_in", "value": "institution", "words": []}]
    assert best["step"]["answer"] == "Login guide"
    inside = [t for i, t in enumerate(d.tickets) if i % 5 < 3 and t.fields["sign_in"] == "institution"]
    assert (best["look"]["wrong"], best["look"]["right"]) == (len(inside), 0)


def test_noise_gives_no_exception():
    r = random.Random(11)
    for seed in range(8):
        tickets = [ticket(i, "Login guide" if r.random() < .15 else "Reset link", country=r.choice("ABCDEFGHIJ"),
                          plan=r.choice("xyz"), message=" ".join(r.choices(["red", "blue", "green", "paper", "dog", "cat"], k=4)))
                   for i in range(300)]
        assert find(dataset(tickets), make_map(one_step()), ANSWERS, SETTINGS)["held"] == []


def test_a_pattern_that_fails_on_the_tickets_kept_back_is_shown_as_dropped():
    # In the "look" positions country Z is always wrong; in the kept-back ones it is always right.
    tickets = []
    for i in range(300):
        z = i % 10 in (0, 1, 3)
        tickets.append(ticket(i, "Login guide" if z and i % 5 < 3 else "Reset link", country="Z" if z else "Y"))
    got = find(dataset(tickets), make_map(one_step()), ANSWERS, SETTINGS)
    assert got["held"] == []
    assert got["dropped"][0]["step"]["when"][0]["value"] == "Z"


def test_grows_a_word_list_from_different_ways_of_saying_it():
    r = random.Random(3)
    ways = ["I moved to another place", "my new university gave me an address", "they closed my old email"]
    tickets = []
    for i in range(400):
        moved = r.random() < .2
        msg = r.choice(ways) if moved else r.choice(["the page is blank", "password is not accepted", "please help"])
        tickets.append(ticket(i, "Move account" if moved else "Reset link", message=msg))
    best = find(dataset(tickets), make_map(one_step()), ANSWERS, SETTINGS)["held"][0]
    hit = best["look"]["wrong"]
    total = sum(1 for i, t in enumerate(tickets) if i % 5 < 3 and t.did == "Move account")
    assert best["step"]["answer"] == "Move account" and hit == total
    assert len(best["step"]["when"][0]["words"]) >= 2


def test_two_conditions_together_when_neither_is_enough():
    tickets = []
    for i in range(600):
        trial, mac = (i // 5) % 2 == 0, (i // 10) % 2 == 0
        tickets.append(ticket(i, "Login guide" if trial and mac else "Reset link",
                              plan="trial" if trial else "paid", system="mac" if mac else "win"))
    best = find(dataset(tickets), make_map(one_step()), ANSWERS, SETTINGS)["held"][0]
    assert {c["value"] for c in best["step"]["when"]} == {"trial", "mac"}


def test_an_exception_already_in_the_map_is_not_offered_again():
    d = dataset(noisy())
    m = make_map(one_step(), one_step("Login guide", [is_("sign_in", "institution")], "s1a", exception_of="s1"))
    assert find(d, m, ANSWERS, SETTINGS)["held"] == []


def test_a_mixed_bag_goes_to_a_person():
    r = random.Random(2)
    tickets = []
    for i in range(400):
        odd = r.random() < .25
        did = r.choice(["Login guide", "Move account", "Take offline"]) if odd else "Reset link"
        tickets.append(ticket(i, did, plan="odd" if odd else "paid"))
    best = find(dataset(tickets), make_map(one_step()), ANSWERS, SETTINGS)["held"][0]
    assert best["step"]["answer"] == "Hand to a person"
