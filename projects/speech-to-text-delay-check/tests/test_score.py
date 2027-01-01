from sttdelay.score import count_errors, mark


def test_wrong_missing_and_extra_words_are_marked():
    assert mark("the cat sat down", "the hat sat") == [
        ["same", "the"], ["wrong", "hat", "cat"], ["same", "sat"], ["missing", "down"]]
    assert mark("go now", "go right now") == [["same", "go"], ["extra", "right"], ["same", "now"]]


def test_an_empty_answer_misses_every_word():
    assert mark("go now", "") == [["missing", "go"], ["missing", "now"]]


def test_errors_are_summed_over_all_sentences():
    assert count_errors(["a b c", "d e"], ["a x c", "d e f"]) == (2, 5)
