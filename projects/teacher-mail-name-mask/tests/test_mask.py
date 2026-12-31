import pytest

from mailmask.mask import check, restore

LOGIN = (
    "Hi, my student Maya Okafor (born 3/14/2017) at Maple Hollow Elementary can't log in. "
    "Maya has tried twice.\n\nThanks,\nMs. Dana Whitfield"
)


def test_names_birth_date_and_school_are_replaced():
    got = check(LOGIN)
    for secret in ("Maya", "Okafor", "3/14/2017", "Maple Hollow", "Dana", "Whitfield"):
        assert secret not in got.masked
    assert "<CHILD 1>" in got.masked
    assert "<ADULT 1>" in got.masked
    assert "<BIRTH DATE 1>" in got.masked
    assert "<SCHOOL 1>" in got.masked
    assert got.status == "ready"


def test_the_first_name_alone_gets_the_same_number():
    got = check(LOGIN)
    assert got.masked.count("<CHILD 1>") == 2
    assert "<CHILD 2>" not in got.masked


def test_changing_a_name_changes_nothing_the_model_sees():
    assert check(LOGIN).masked == check(LOGIN.replace("Maya", "Priya")).masked


def test_restore_puts_the_names_back():
    got = check(LOGIN)
    assert restore("I reset <CHILD 1>'s password, <ADULT 1>.", got.tags) == (
        "I reset Maya Okafor's password, Dana Whitfield."
    )


@pytest.mark.parametrize(
    "text, word",
    [
        ("Hi, can you help? Since Monday Will cannot open any book.", "Will"),
        ("Hi, can you help? The tablet of jaxon is frozen.", "jaxon"),
        ("Please reset the login for the girl in my class, her student number is 20394857.", "20394857"),
        ("Hello, the report for Aaliyah Brooks is empty.", "Brooks"),
    ],
)
def test_a_doubtful_word_is_either_hidden_or_holds_the_mail(text, word):
    got = check(text)
    if word in got.masked:
        assert got.status == "held"
        assert word in [d["word"] for d in got.doubts]


def test_a_name_that_is_also_a_word_is_held_and_marked():
    got = check("Hello, since Monday Will cannot open any book.")
    assert got.status == "held"
    assert [d["word"] for d in got.doubts] == ["Will"]
    d = got.doubts[0]
    assert "Hello, since Monday Will cannot open any book."[d["start"] : d["end"]] == "Will"


def test_a_person_can_hide_the_doubtful_word():
    got = check("Hello, since Monday Will cannot open any book.", hide=["Will"])
    assert got.status == "ready"
    assert got.masked == "Hello, since Monday <CHILD 1> cannot open any book."


def test_a_person_can_say_it_is_not_a_name():
    got = check("Hello, since Monday Will cannot open any book.", keep=["Will"])
    assert got.status == "ready"
    assert "Will" in got.masked


def test_keep_never_releases_a_word_the_detector_is_sure_of():
    got = check(LOGIN, keep=["Maya", "Okafor"])
    assert "Maya" not in got.masked


def test_a_plain_mail_is_not_held():
    got = check("Hello, the app keeps freezing on page four. Can you help? Thank you.")
    assert got.status == "ready"
    assert got.doubts == []
    assert got.tags == {}


def test_a_typed_tag_cannot_pose_as_a_replaced_name():
    got = check("My student Maya Okafor says <CHILD 1> is not her name.")
    assert got.masked.count("<CHILD 1>") == 1
