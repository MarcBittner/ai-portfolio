"""The supplier's agent: a real TLS server that demands the caller's certificate."""

import json
import socket
import ssl
import threading
from dataclasses import dataclass

from cryptography import x509

from . import a2a_forms
from .zones import CARD_PATH

MAX_REQUEST = 16384


@dataclass
class Order:
    served: str  # which certificate was on the line
    buyer: str
    order: dict


class Supplier:
    def __init__(self, world, shape, served, registered_buyers, may_order):
        self.world, self.shape = world, shape
        self.served, self.later = served, None
        self.registered = "".join(world.buyer(b).cert_pem for b in registered_buyers)
        self.may_order = may_order
        self.leaf = world.leaf(served, **shape)
        self.card = b""
        self.orders, self.log = [], []
        self._threads, self._connections = [], 0
        self._socket = socket.create_server(("127.0.0.1", 0))
        self._socket.settimeout(0.1)
        self.port = self._socket.getsockname()[1]
        self._stop = threading.Event()
        self._acceptor = threading.Thread(target=self._accept, daemon=True)
        self._acceptor.start()

    def serve_from_second_connection(self, served):
        self.later = served

    def close(self):
        self._stop.set()
        self._acceptor.join(timeout=2)
        self.wait()
        self._socket.close()

    def wait(self):
        """Returns once every connection so far has been dealt with, so that the counts are final."""
        for thread in list(self._threads):
            thread.join(timeout=3)

    def _context(self, served):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_3
        context.load_cert_chain(self.world.leaf(served, **self.shape).path)
        # The list of buyers it knows is its trust store: their certificates and nothing else.
        context.load_verify_locations(cadata=self.registered)
        context.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
        context.verify_mode = ssl.CERT_REQUIRED
        context.num_tickets = 0
        return context

    def _accept(self):
        while not self._stop.is_set():
            try:
                raw, _ = self._socket.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            served = self.later if self.later and self._connections else self.served
            self._connections += 1
            thread = threading.Thread(target=self._handle, args=(raw, served), daemon=True)
            self._threads.append(thread)
            thread.start()

    def _handle(self, raw, served):
        raw.settimeout(2)
        try:
            with self._context(served).wrap_socket(raw, server_side=True) as tls:
                subject = x509.load_der_x509_certificate(tls.getpeercert(binary_form=True)).subject
                buyer = subject.rfc4514_string().removeprefix("CN=")
                self.log.append(f"TLS: accepted the client certificate of {buyer}")
                self._serve_requests(tls, served, buyer)
        except ssl.SSLCertVerificationError as error:
            self.log.append(f"TLS: refused the client certificate: {error.verify_message}")
        except (OSError, ValueError) as error:
            self.log.append(f"connection ended: {getattr(error, 'reason', None) or type(error).__name__}")
        finally:
            raw.close()

    def _serve_requests(self, tls, served, buyer):
        reader = tls.makefile("rb")
        while True:
            request_line = reader.readline(MAX_REQUEST).decode("latin-1").split()
            if len(request_line) != 3:
                return
            method, path, _ = request_line
            headers = {}
            while (line := reader.readline(MAX_REQUEST).decode("latin-1").strip()):
                name, _, value = line.partition(":")
                headers[name.lower()] = value.strip()
            body = reader.read(min(int(headers.get("content-length", 0)), MAX_REQUEST))
            status, answer = self._answer(method, path, body, served, buyer)
            self.log.append(f"{method} {path} from {buyer}: {status}")
            head = f"HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {len(answer)}\r\n\r\n"
            tls.sendall(head.encode() + answer)

    def _answer(self, method, path, body, served, buyer):
        if method == "GET" and path == CARD_PATH:
            return "200 OK", self.card
        if method == "POST" and path == "/a2a":
            if buyer not in self.may_order:
                return "403 Forbidden", b'{"error": "this buyer may not order"}'
            try:
                order = a2a_forms.read_order(body)
            except Exception:  # the SDK raises several kinds for a malformed message
                return "400 Bad Request", b'{"error": "not a SendMessage request"}'
            self.orders.append(Order(served, buyer, order))
            return "200 OK", json.dumps(a2a_forms.order_reply()).encode()
        return "404 Not Found", b"{}"
