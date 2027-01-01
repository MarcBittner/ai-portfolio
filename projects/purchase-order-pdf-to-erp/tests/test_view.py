from poerp.view import _short, sentence


def test_item_number_keeps_its_capitals():
    assert _short("TL-500 is not known.") == "TL-500 is not known"
    assert _short("Price 1 on the order.") == "price 1 on the order"


def test_a_waiting_order_does_not_say_nothing_waits():
    record = {"result": {"held": None, "lines": [{"status": "clean", "holds": []}]},
              "pending": True, "erp_number": None}
    assert "nothing waits" not in sentence(record, True)
