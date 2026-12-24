import pytest

from proofdesk.accounts import AccountError, normalise


def test_us_routing_number_checksum():
    # Weights 3, 7, 1 repeated over 0 2 1 0 0 0 0 2 1: 7*2 + 1*1 + 7*2 + 1*1 = 30, and 30 divides by 10.
    assert normalise("021000021", "0045 2210-87") == "US:021000021:0045221087"
    with pytest.raises(AccountError, match="routing number"):
        normalise("021000022", "0045221087")


def test_iban_checksum_and_spaces():
    assert normalise("", "gb82 WEST 1234 5698 7654 32") == "IBAN:GB82WEST12345698765432"
    with pytest.raises(AccountError, match="IBAN"):
        normalise("", "GB82 WEST 1234 5698 7654 33")


@pytest.mark.parametrize("routing,number", [("", ""), ("021000021", ""), ("021000021", "12"), ("abc", "123456"), ("", "1" * 500), ("٠٢١٠٠٠٠٢١", "123456")])
def test_rubbish_is_refused_with_a_sentence(routing, number):
    with pytest.raises(AccountError):
        normalise(routing, number)
