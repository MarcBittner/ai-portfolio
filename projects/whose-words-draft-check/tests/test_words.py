from ninedrafts import find, show


def verdict(text, variant="A"):
    return find.find_quote(show.load("ep1", variant), text)


def test_figures_meet_number_words_and_uh_and_doubles_are_ignored():
    hit = verdict("the bakery does about 50,000 loaves a year")
    assert hit.found and hit.speakers == {"Teodor Vasquill"}


def test_fifteen_does_not_meet_fifty():
    assert not verdict("the town has given out 15 permits for food trucks").found


def test_invented_quote_is_found_at_no_minute():
    hit = verdict("Trucks have cut my lunch sales in half.")
    assert not hit.found and hit.nearest is not None


def test_ellipsis_may_not_hide_not():
    hit = verdict("Saturdays the trucks take a bite ... touch the bread")
    assert not hit.found and hit.problem == "ellipsis_hides"


def test_a_word_left_out_without_a_mark():
    hit = verdict("they do touch the bread")
    assert not hit.found and hit.problem == "word_left_out"


def test_two_pieces_joined_without_a_mark():
    hit = verdict("A bench and a smile solved most of it, but they do not touch the bread.")
    assert not hit.found and hit.problem == "joined"


def test_two_speakers_glued():
    hit = verdict("Too long. I buy the spaces.")
    assert not hit.found and hit.problem in {"joined", "two_speakers"}
