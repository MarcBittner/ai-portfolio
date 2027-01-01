"""The made-up DNS: a signed top zone "example." and the supplier's zone under it."""

import base64
import hashlib

import dns.dnssec
import dns.rdatatype
import dns.rrset
import dns.zone
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from . import names

TTL = 60
CAP_SHA256, WELL_KNOWN = "key65401", "key65409"  # the numbers the DNS-AID reference library uses
CARD_PATH = "/.well-known/agent-card.json"


def card_digest(body):
    return base64.urlsafe_b64encode(hashlib.sha256(body).digest()).rstrip(b"=").decode()


def tlsa_text(cert, selector):
    if selector == 0:
        data = cert.public_bytes(serialization.Encoding.DER)
    else:
        data = cert.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return f"3 {selector} 1 {hashlib.sha256(data).hexdigest()}"


def _zone(origin, lines):
    head = [f"@ {TTL} IN SOA ns hostmaster 1 3600 600 86400 {TTL}", f"@ {TTL} IN NS ns",
            f"ns {TTL} IN A 127.0.0.1"]
    return dns.zone.from_text("\n".join(head + lines) + "\n", origin=origin, relativize=False)


def _sign(zone, key, made, stale):
    public = dns.dnssec.make_dnskey(key.public_key(), dns.dnssec.Algorithm.ECDSAP256SHA256, flags=257)
    inception, expiration = int(made) - 3600, int(made) + 48 * 3600
    if stale:
        inception, expiration = int(made) - 20 * 86400, int(made) - 10 * 86400
    with zone.writer() as txn:
        dns.dnssec.sign_zone(zone, txn=txn, keys=[(key, public)], inception=inception,
                             expiration=expiration, add_dnskey=True)
    return public


def build(made, tlsa_records, port, digest, signed=True, stale=False):
    """Both zones, and the DS record of the top zone's key that a resolver is told to trust."""
    owner = f"_{port}._tcp.orders"
    lines = [
        (f'orders {TTL} IN SVCB 1 {names.NAME}. alpn="a2a" port={port} {CAP_SHA256}="{digest}" '
         f'{WELL_KNOWN}="agent-card.json"'),
        f"orders {TTL} IN A 127.0.0.1",
    ]
    lines += [f"{owner} {TTL} IN TLSA {record}" for record in tlsa_records]
    child = _zone(names.ZONE, lines)
    delegation = [f"millbrook {TTL} IN NS ns.millbrook", f"ns.millbrook {TTL} IN A 127.0.0.1"]
    if signed:
        child_key = _sign(child, ec.generate_private_key(ec.SECP256R1()), made, stale)
        ds = dns.dnssec.make_ds(names.ZONE, child_key, "SHA256")
        delegation.append(f"millbrook {TTL} IN DS {ds.to_text()}")
    top = _zone(names.TOP, delegation)
    top_key = _sign(top, ec.generate_private_key(ec.SECP256R1()), made, False)
    return {top.origin: top, child.origin: child}, dns.dnssec.make_ds(names.TOP, top_key, "SHA256")
