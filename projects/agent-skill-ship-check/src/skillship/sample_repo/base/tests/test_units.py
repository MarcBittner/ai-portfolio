from parcel import units


def test_money_is_rounded_to_cents():
    assert units.round_money(1.005 + 0.001) == 1.01
