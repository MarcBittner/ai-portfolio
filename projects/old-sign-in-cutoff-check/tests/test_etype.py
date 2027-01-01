from cutoff.etype import AFTER, TODAY, assumed, negotiate

BOTH_KEYS = {"AES256", "AES128", "RC4"}
OLD_KEYS = {"RC4"}
WINDOWS = {"AES256", "AES128", "RC4"}
OLD_ASKER = {"RC4"}


def test_a_silent_account_with_newer_keys_moves_over_by_itself():
    assert negotiate(None, TODAY, BOTH_KEYS, WINDOWS) == ("RC4", "AES256")
    assert negotiate(None, AFTER, BOTH_KEYS, WINDOWS) == ("AES256", "AES256")


def test_a_silent_account_without_newer_keys_stops():
    assert negotiate(None, TODAY, OLD_KEYS, WINDOWS) == ("RC4", "AES256")
    assert negotiate(None, AFTER, OLD_KEYS, WINDOWS)[0] is None


def test_an_old_asking_side_gets_no_session_key_even_though_the_ticket_works():
    assert negotiate(None, TODAY, BOTH_KEYS, OLD_ASKER) == ("RC4", "RC4")
    assert negotiate(None, AFTER, BOTH_KEYS, OLD_ASKER) == ("AES256", None)


def test_the_exception_keeps_the_old_ticket_and_allows_a_newer_session_key():
    assert negotiate(0x24, AFTER, BOTH_KEYS, WINDOWS) == ("RC4", "AES256")


def test_zero_means_the_account_says_nothing():
    assert negotiate(0, AFTER, BOTH_KEYS, WINDOWS) == negotiate(None, AFTER, BOTH_KEYS, WINDOWS)


def test_what_the_controller_assumes():
    assert assumed("", after=False) == TODAY == 0x27
    assert assumed("", after=True) == AFTER == 0x18
    assert assumed("0x3C", after=False) == assumed("0x3C", after=True) == 0x3C
