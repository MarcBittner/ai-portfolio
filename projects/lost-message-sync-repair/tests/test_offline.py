import socket

from conftest import Visitor


def test_everything_runs_with_the_network_off(server, monkeypatch):
    real = socket.socket.connect
    asked = []

    def only_this_machine(sock, address):
        asked.append(address[0])
        if address[0] != "127.0.0.1":
            raise OSError("network is off")
        return real(sock, address)

    monkeypatch.setattr(socket.socket, "connect", only_this_machine)
    visitor = Visitor(server)
    for fault in ("lost", "twice", "order", "both_same", "both_other"):
        visitor.change(fault, job=f"OT-10{len(asked) % 9 + 1}", field="title", value=f"Checked {fault}")
    visitor.compare()
    assert asked and set(asked) == {"127.0.0.1"}
