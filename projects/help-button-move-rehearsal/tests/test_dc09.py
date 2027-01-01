import pytest

from buttonmove import dc09
from buttonmove.clock import at
from buttonmove.data import event

GOOD = dc09.frame(event(at(2027, 1, 2, 19), "0417", "101", 12))


def test_check_sum_is_the_one_the_trade_uses():
    assert dc09.crc(b"123456789") == 0xBB3D


def test_a_frame_comes_back_as_it_was_sent():
    m = dc09.parse(GOOD)
    assert (m["acct"], m["code"], m["seq"], m["t"]) == ("0417", "101", 12, at(2027, 1, 2, 19))
    assert dc09.ack(m)[9:14] == b'"ACK"'


@pytest.mark.parametrize("damaged, why", [
    (GOOD[:5] + b"0001" + GOOD[9:], "length"),
    (GOOD.replace(b"#0417|", b"#0418|"), "check sum"),
    (GOOD[:-6], "cut"),
    (b"", "cut"),
])
def test_damage_is_refused_and_named(damaged, why):
    with pytest.raises(dc09.Refused, match=why):
        dc09.parse(damaged)
