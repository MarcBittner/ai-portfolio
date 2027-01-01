"""The certificate that is checked has to be the one on the line that carries the order."""
import socket
import ssl

import pytest

from agentcheck import checker
from agentcheck.spec import Spec
from agentcheck.stage import Stage


class Reconnects(checker.Line):
    """What the checker must not be: one connection to look, another one to send."""

    def before_order(self):
        self.reconnect()


def swapped_after_first_connection(world, line_class):
    with Stage(world, Spec()) as stage:
        stage.supplier.serve_from_second_connection("second")
        result = checker.check(stage.buyer, line_class=line_class)
        stage.supplier.wait()
        return result, stage.supplier.orders


def test_order_goes_over_the_checked_connection(world):
    result, orders = swapped_after_first_connection(world, checker.Line)
    assert result.verdict == "sent"
    assert [o.served for o in orders] == ["genuine"]


def test_two_connections_would_hand_the_order_to_the_other_certificate(world):
    _, orders = swapped_after_first_connection(world, Reconnects)
    assert [o.served for o in orders] == ["second"]


def test_tls13_refusal_of_our_certificate_arrives_only_at_the_first_read(world):
    with Stage(world, Spec(buyer_known=False)) as stage:
        ctx = checker.client_context(stage.buyer)
        with socket.create_connection(("127.0.0.1", stage.supplier.port), 3) as raw:
            tls = ctx.wrap_socket(raw, server_hostname="orders.millbrook.example")
            assert tls.version() == "TLSv1.3"  # a naive client stops here and reports success
            with pytest.raises(ssl.SSLError):
                tls.sendall(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n")
                assert tls.recv(1), "connection closed"
        stage.supplier.wait()
        assert any("refused the client certificate" in line for line in stage.supplier.log)
        assert stage.supplier.orders == []


def test_an_address_for_keys_inside_the_card_is_not_followed(world):
    with socket.socket() as trap:
        trap.bind(("127.0.0.1", 0))
        trap.listen()
        trap.setblocking(False)
        url = f"https://orders.millbrook.example:{trap.getsockname()[1]}/keys"
        with Stage(world, Spec(), card_key_url=url) as stage:
            assert checker.check(stage.buyer).verdict == "sent"
        with pytest.raises(BlockingIOError):
            trap.accept()
