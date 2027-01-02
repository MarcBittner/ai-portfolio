from clipcheck.posts import why_line
from clipcheck.words import risky


def test_why_line_counts_inquiries_not_views():
    assert why_line("mistake") == (
        "Posts that open with a mistake brought 19 inquiries from 13 posts; those that open with a gain 6 from 15.")


def test_why_line_says_when_there_are_too_few():
    assert why_line("joke") == "Posts that open with a joke: too few posts to tell (3)."


def test_word_list_matches_whole_words_only():
    assert risky("You will double your money.")
    assert not risky("The bestseller was a profitable read.")
