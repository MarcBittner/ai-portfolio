"""For comparison: an ordinary HTTPS client, properly set up. Chain, name and dates; no signed DNS, no card digest."""

import http.client
import json
import time

import dns.message
import dns.query
import dns.rdtypes.svcbbase

from . import a2a_forms, names
from .checker import LIMIT_SECONDS, Line


def send(buyer):
    """Looks the agent up the ordinary way and sends the order. True if the order was accepted."""
    try:
        def ask(name, kind):
            reply = dns.query.udp(dns.message.make_query(name, kind), "127.0.0.1", port=buyer.dns_port, timeout=1)
            return reply.answer[0][0]

        record = ask(f"{names.NAME}.", "SVCB")
        address = ask(record.target.to_text(), "A").address
        port = record.params[dns.rdtypes.svcbbase.ParamKey.PORT].port
        line = Line(buyer, address, port, time.monotonic() + LIMIT_SECONDS)
        try:
            status, _ = line.request("POST", "/a2a", json.dumps(a2a_forms.order_request()))
        finally:
            line.close()
        return status == 200
    except (OSError, IndexError, http.client.HTTPException, dns.exception.DNSException):
        return False
