from clipcheck.captions import check_caption, numbers, x_length

CUT = "We bought that building for four million and sold it for eleven. Most of that seven million went to the lender."


def test_numbers_are_read_as_words_and_digits():
    assert numbers("four million, then $4M and 4,000,000") == {4_000_000}
    assert numbers("two hundred and sixty apartments, forty percent, 40%") == {260, 40}


def test_caption_stands_when_its_numbers_are_in_the_cut():
    assert check_caption("instagram", "Four million in, eleven out. Seven million of it was not ours.", CUT, 20)["ok"]


def test_caption_falls_when_its_number_is_cut_away():
    shorter = CUT.split(". ")[0] + "."
    result = check_caption("instagram", "Seven million went to the lender.", shorter, 10)
    assert not result["ok"]
    assert "7 million" in result["problems"][0]


def test_quoted_words_must_be_in_the_cut():
    assert not check_caption("linkedin", 'He said "we never lose".', CUT, 10)["ok"]
    assert check_caption("linkedin", 'He said “went to the lender”.', CUT, 10)["ok"]


def test_x_counts_links_as_23_and_emoji_as_2():
    assert x_length("abc") == 3
    assert x_length("see https://example.com/a/very/long/address/indeed/yes") == 4 + 23
    assert x_length("ok 👍🏽") == 5
    assert x_length("“quote” — dash…") == 16


def test_x_limit_and_short_length():
    assert not check_caption("x", "a" * 281, CUT, 20)["ok"]
    assert check_caption("x", "a" * 280, CUT, 20)["ok"]
    assert not check_caption("youtube", "fine", CUT, 181)["ok"]
