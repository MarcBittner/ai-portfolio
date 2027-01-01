"""The four checks. All it is given is what a buyer has: a name, a resolver's trust anchor, its own certificate."""

import hashlib
import http.client
import ipaddress
import json
import socket
import ssl
import time
from dataclasses import dataclass, field

import dns.rdtypes.svcbbase
from cryptography import x509
from cryptography.hazmat.primitives import serialization

from . import a2a_forms, names
from .resolver import Resolver
from .zones import CARD_PATH, card_digest

LIMIT_SECONDS = 5
TITLES = [
    "The address book entry is genuine",
    "The ID card is valid",
    "It is the ID card the supplier announced",
    "Its description is unchanged, and it accepts our agent",
]
TWO_READINGS = (
    "Either somebody else holds a card for this name, or the supplier renewed its card and did not "
    "update its entry. Call them on a number you already have."
)
NEITHER_REPLACES = (
    "Why both: the ordinary check cannot tell a wrongly issued certificate from the right one, and the "
    "TLSA record (usage 3) by itself does not look at names or dates (RFC 7671, 5.1)."
)


@dataclass
class Buyer:
    dns_port: int
    anchor_ds: object
    trust_file: str  # the certificate authorities this buyer trusts
    cert_path: str  # the buyer's own certificate and key


@dataclass
class Check:
    title: str
    state: str = "not reached"  # passed, failed, unproven or not reached
    sentence: str = ""
    evidence: str = ""


@dataclass
class Result:
    verdict: str = "sent"  # sent, refused or unproven
    stopped_at: int | None = None
    checks: list = field(default_factory=lambda: [Check(t) for t in TITLES])

    @property
    def headline(self):
        if self.verdict == "sent":
            return "Order sent: all four checks passed"
        if self.verdict == "refused":
            return f"Refused at check {self.stopped_at}. The order was not sent."
        return f"Cannot be proven at check {self.stopped_at}. The order waits for a person."

    def passed(self, number, sentence, evidence):
        self.checks[number - 1] = Check(TITLES[number - 1], "passed", sentence, evidence)

    def stop(self, number, verdict, sentence, evidence):
        state = "failed" if verdict == "refused" else "unproven"
        self.checks[number - 1] = Check(TITLES[number - 1], state, sentence, evidence)
        self.verdict, self.stopped_at = verdict, number
        return self


def client_context(buyer):
    """An ordinary, properly set up TLS client that also shows its own certificate."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.load_verify_locations(buyer.trust_file)
    context.load_cert_chain(buyer.cert_path)
    return context


class Line:
    """One TLS connection. What is checked on it and what is sent over it cannot be two different things."""

    def __init__(self, buyer, address, port, deadline):
        self.buyer, self.address, self.port, self.deadline = buyer, address, port, deadline
        self.connect()

    def _left(self):
        return max(0.05, self.deadline - time.monotonic())

    def connect(self):
        raw = socket.create_connection((self.address, self.port), self._left())
        try:
            self.tls = client_context(self.buyer).wrap_socket(raw, server_hostname=names.NAME)
        except Exception:
            raw.close()
            raise
        self.http = http.client.HTTPConnection(names.NAME, self.port)
        self.http.auto_open = 0  # without this a closed connection is silently opened again
        self.http.sock = self.tls

    def reconnect(self):
        self.close()
        self.connect()

    def before_order(self):
        """Nothing happens between the checks and the order."""

    def request(self, method, path, body=None):
        self.tls.settimeout(self._left())
        headers = {"A2A-Version": a2a_forms.VERSION}
        if body is not None:
            headers["Content-Type"] = "application/json"
        self.http.request(method, path, body=body, headers=headers)
        response = self.http.getresponse()
        return response.status, response.read(65536)

    def close(self):
        self.http.close()


def _certificate_text(der):
    cert = x509.load_der_x509_certificate(der)
    san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    spki = cert.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return "\n".join([
        f"subject: {cert.subject.rfc4514_string()}",
        f"name in it: {', '.join(san.get_values_for_type(x509.DNSName))}",
        f"issued by: {cert.issuer.rfc4514_string()}",
        f"valid: {cert.not_valid_before_utc:%Y-%m-%d %H:%M} to {cert.not_valid_after_utc:%Y-%m-%d %H:%M} UTC",
        f"SHA-256 of the certificate: {hashlib.sha256(der).hexdigest()}",
        f"SHA-256 of its public key: {hashlib.sha256(spki).hexdigest()}",
    ])


def _shown_certificate(buyer, address, port, deadline):
    """After a failed handshake: fetched once more, unverified, only to show it. Nothing is sent on it."""
    context = client_context(buyer)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    try:
        with (
            socket.create_connection((address, port), max(0.05, deadline - time.monotonic())) as raw,
            context.wrap_socket(raw, server_hostname=names.NAME) as tls,
        ):
            return _certificate_text(tls.getpeercert(binary_form=True))
    except OSError:
        return "(could not be fetched)"


def _entry(buyer, result, deadline):
    """Check 1. Returns what the signed DNS entry says, or None when the order stops here."""
    lookups = []
    with Resolver(buyer.dns_port, buyer.anchor_ds) as resolver:
        def ask(name, kind):
            answer = resolver.lookup(name, kind, timeout=max(0.05, min(1.5, deadline - time.monotonic())))
            lookups.append(answer)
            return answer

        svcb = ask(f"{names.NAME}.", "SVCB")
        port = address = digest = tlsa = None
        if svcb.rdatas:
            record = svcb.rdatas[0]
            port = record.params[dns.rdtypes.svcbbase.ParamKey.PORT].port
            cap = record.params.get(dns.rdtypes.svcbbase.ParamKey(65401))
            digest = cap.value.decode() if cap else None
            a = ask(record.target.to_text(), "A")
            address = a.records[0] if a.records else None
            tlsa = ask(f"_{port}._tcp.{names.NAME}.", "TLSA")
    evidence = "\n".join(
        ["Asked a validating resolver (Unbound). Trust anchor: the made-up top zone \"example.\"."]
        + [answer.describe() for answer in lookups])
    statuses = {answer.status for answer in lookups}
    if "bogus" in statuses:
        # RFC 8914: 10 is "RRSIGs Missing".
        missing = any(answer.status == "bogus" and "EDE 10" in answer.ede for answer in lookups)
        flaw = "should be signed, and the signature is missing" if missing else "carries a signature that does not hold"
        result.stop(1, "refused", f"The entry {flaw}. Somebody may have changed it, or the supplier's DNS is "
                    "broken. Do not send.", evidence)
    elif "indeterminate" in statuses:
        result.stop(1, "unproven", "The address book did not answer, so the entry cannot be proven. Try again "
                    "or ask a person.", evidence)
    elif "insecure" in statuses:
        result.stop(1, "unproven", "The supplier does not sign its entries, so this one cannot be proven. That "
                    "is a gap in their setup, and a person has to decide.",
                    evidence + "\nAn insecure TLSA record is unusable and proves nothing (RFC 6698, 4.1).")
    elif not (port and digest and address):
        result.stop(1, "unproven", "There is no complete entry for this agent, so it cannot be proven.", evidence)
    elif not ipaddress.ip_address(address).is_loopback:
        result.stop(1, "refused", "The entry points outside this demo. Do not send.", evidence)
    else:
        result.passed(1, "The supplier's DNS entry is signed, and the signatures hold all the way from the top.",
                      evidence)
        return address, port, digest, tlsa
    return None


HANDSHAKE = {
    10: "The supplier's ID card has run out.",
    62: "The ID card is for a different name than the one we called.",
    19: "The ID card comes from an authority nobody here trusts.",
    20: "The ID card comes from an authority nobody here trusts.",
    21: "The ID card comes from an authority nobody here trusts.",
}


def _matches(tlsa_records, der):
    cert = x509.load_der_x509_certificate(der)
    spki = cert.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    usable = [r for r in tlsa_records if r.usage == 3 and r.mtype == 1 and r.selector in (0, 1)]
    found = any(r.cert == hashlib.sha256(der if r.selector == 0 else spki).digest() for r in usable)
    return usable, found


def check(buyer, line_class=Line):
    result = Result()
    deadline = time.monotonic() + LIMIT_SECONDS
    entry = _entry(buyer, result, deadline)
    if entry is None:
        return result
    address, port, digest, tlsa = entry

    connect = f"TLS connection to {address} port {port}, asking for the name {names.NAME}"
    try:
        line = line_class(buyer, address, port, deadline)
    except ssl.SSLCertVerificationError as error:
        sentence = HANDSHAKE.get(error.verify_code, "The ID card did not pass the ordinary check.")
        return result.stop(2, "refused", sentence, "\n".join([
            connect, f"handshake failed: verify_code {error.verify_code}, {error.verify_message}",
            "The certificate offered (fetched again only to show it):",
            _shown_certificate(buyer, address, port, deadline)]))
    except OSError as error:
        return result.stop(2, "unproven", "No secure connection came about, so the ID card cannot be checked.",
                           f"{connect}\n{type(error).__name__}")
    try:
        return _on_the_line(line, result, connect, digest, tlsa)
    finally:
        line.close()


def _on_the_line(line, result, connect, digest, tlsa):
    der = line.tls.getpeercert(binary_form=True)
    result.passed(2, "An authority we trust issued it, for this name, and it is in date.", "\n".join([
        connect, f"{line.tls.version()}, chain, name and dates verified by Python's ssl module",
        _certificate_text(der)]))

    records = "\n".join(f"  {r}" for r in tlsa.records)
    if not tlsa.records:
        return result.stop(3, "unproven", "The supplier has announced no ID card, so this one cannot be proven to "
                           "be theirs. A person has to decide.", tlsa.describe())
    usable, found = _matches(tlsa.rdatas, der)
    compare = f"TLSA record(s) in the signed entry:\n{records}\nCertificate on this connection:\n{_certificate_text(der)}"
    if not usable:
        return result.stop(3, "unproven", "The announcement is in a form this checker does not use.", compare)
    if not found:
        return result.stop(3, "refused", "This card is not the one the supplier announced. " + TWO_READINGS,
                           f"{compare}\nNo record matches.\n{NEITHER_REPLACES}")
    result.passed(3, "Its fingerprint is the one written into the supplier's signed entry.",
                  f"{compare}\nMatch.\n{NEITHER_REPLACES}")

    request = f"GET {CARD_PATH} (same connection)"
    try:
        status, body = line.request("GET", CARD_PATH)
    except (OSError, http.client.HTTPException) as error:
        reason = getattr(error, "reason", None) or type(error).__name__
        return result.stop(4, "refused", "The supplier's agent does not accept our ID card.",
                           f"{request}\nThe first read failed: {reason}\n"
                           "In TLS 1.3 a refusal of our certificate shows up here, not at the handshake.")
    if status != 200:
        return result.stop(4, "refused", "The supplier's agent did not hand out its description.",
                           f"{request}\nHTTP {status}")
    seen = card_digest(body)
    compared = (f"{request}\nSHA-256 in the signed entry (cap-sha256): {digest}\n"
                f"SHA-256 of what was served:            {seen}\n{body.decode(errors='replace')}")
    if seen != digest:
        return result.stop(4, "refused", "The agent's description is not the one the supplier signed for.", compared)

    line.before_order()
    order = json.dumps(a2a_forms.order_request())
    try:
        status, reply = line.request("POST", "/a2a", order)
    except (OSError, http.client.HTTPException) as error:
        return result.stop(4, "unproven", "The connection broke while the order was on its way. Ask the supplier "
                           "whether it arrived.", f"POST /a2a\n{type(error).__name__}")
    sent = f"{compared}\n\nPOST /a2a (same connection)\n{order}\n\nHTTP {status}\n{reply.decode(errors='replace')}"
    if status != 200:
        return result.stop(4, "refused", "The supplier's agent will not take an order from us.", sent)
    result.passed(4, "The description matches, the supplier knows our agent, and it took the order.", sent)
    return result
