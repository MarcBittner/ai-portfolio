from partdesk import rules
from partdesk.catalog import PARTS


def part(model, part_type, serial):
    return rules.expected(f"{model}-{serial:04d}", part_type).order


def test_serial_break_picks_the_range_on_each_side():
    before, after = part("WR4", "drive belt", 299), part("WR4", "drive belt", 300)
    assert before and after and before != after
    assert PARTS[before].serial_to == 299
    assert PARTS[after].serial_from == 300


def test_replaced_by_chain_ends_at_the_current_number():
    number = part("WR4", "drive belt", 417)
    assert PARTS[number].replaced_by is None
    assert any(p.replaced_by == number for p in PARTS.values())


def test_current_number_wins_over_old_stock_on_the_shelf():
    number = part("WR4", "proximity sensor", 118)
    old = [p for p in PARTS.values() if p.replaced_by == number]
    assert PARTS[number].on_hand == 0
    assert old[0].on_hand > 0


def test_unregistered_serial_gets_no_part():
    result = rules.expected("WR4-1290", "drive belt")
    assert result.order is None
    assert "register" in result.reason
