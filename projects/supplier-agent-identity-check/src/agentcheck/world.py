"""Keys and certificates, made when the process starts and again every 12 hours."""

import datetime
import pathlib
import tempfile
import threading
import time
from dataclasses import dataclass

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from . import names

LIFETIME = 12 * 3600
HOUR = datetime.timedelta(hours=1)


def _new_key(kind):
    if kind == "rsa":
        return rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return ec.generate_private_key(ec.SECP256R1())


def _pem(cert):
    return cert.public_bytes(serialization.Encoding.PEM).decode()


def _key_pem(key):
    return key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()


def _name(common):
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common)])


def _build(subject, issuer, public_key, signer, not_before, not_after, extensions):
    builder = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(public_key)
        .serial_number(x509.random_serial_number())
        .not_valid_before(not_before)
        .not_valid_after(not_after)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(public_key), critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()), critical=False)
    )
    for extension, critical in extensions:
        builder = builder.add_extension(extension, critical=critical)
    return builder.sign(signer, hashes.SHA256())


def _ca_extensions():
    usage = x509.KeyUsage(True, False, False, False, False, True, True, False, False)
    return [(x509.BasicConstraints(ca=True, path_length=None), True), (usage, True)]


@dataclass
class Authority:
    cert: x509.Certificate
    key: object
    chain_pem: str = ""  # what a server sends after its own certificate


@dataclass
class Leaf:
    cert: x509.Certificate
    cert_pem: str
    chain_pem: str
    key: object
    path: str  # certificate, chain and key in one file, for Python's ssl module
    issuer: str


class World:
    def __init__(self, now=None, previous=None):
        self.made = now if now is not None else time.time()
        self.now = datetime.datetime.fromtimestamp(self.made, datetime.UTC)
        self.previous = previous
        self._dir = tempfile.TemporaryDirectory(prefix="agentcheck-")
        self.dir = pathlib.Path(self._dir.name)
        self._lock = threading.RLock()
        self._leaves = {}
        self.roots = {n: self._root(n) for n in (names.AUTHORITY_A, names.AUTHORITY_B, names.AUTHORITY_UNKNOWN)}
        self.intermediates = {n: self._intermediate(n) for n in self.roots}
        self.trust_file = str(self.dir / "trusted.pem")
        pathlib.Path(self.trust_file).write_text(
            _pem(self.roots[names.AUTHORITY_A].cert) + _pem(self.roots[names.AUTHORITY_B].cert)
        )

    def _root(self, name):
        key = _new_key("ec")
        cert = _build(_name(name), _name(name), key.public_key(), key,
                      self.now - HOUR, self.now + 240 * HOUR, _ca_extensions())
        return Authority(cert, key)

    def _intermediate(self, name):
        root, key = self.roots[name], _new_key("ec")
        cert = _build(_name(f"{name} intermediate"), root.cert.subject, key.public_key(), root.key,
                      self.now - HOUR, self.now + 240 * HOUR, _ca_extensions())
        return Authority(cert, key, _pem(cert))

    def issue(self, authority, dns_name, key, purpose, not_before, not_after):
        usage = x509.KeyUsage(True, False, False, False, False, False, False, False, False)
        extensions = [
            (x509.SubjectAlternativeName([x509.DNSName(dns_name)]), False),
            (x509.BasicConstraints(ca=False, path_length=None), True),
            (usage, True),
            (x509.ExtendedKeyUsage([purpose]), False),
        ]
        cert = _build(_name(dns_name), authority.cert.subject, key.public_key(), authority.key,
                      not_before, not_after, extensions)
        handle, path = tempfile.mkstemp(suffix=".pem", dir=self.dir)
        with open(handle, "w") as out:
            out.write(_pem(cert) + authority.chain_pem + _key_pem(key))
        issuer = authority.cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value
        return Leaf(cert, _pem(cert), authority.chain_pem, key, path, issuer)

    def leaf(self, served, key="ec", intermediate=False, wildcard=False):
        """A supplier-side certificate: genuine, renewed, samekey, second, expired, unknown_ca or wrong_name."""
        ident = (served, key, intermediate, wildcard)
        with self._lock:
            if ident in self._leaves:
                return self._leaves[ident]
            authority_name = {"second": names.AUTHORITY_B, "unknown_ca": names.AUTHORITY_UNKNOWN}.get(
                served, names.AUTHORITY_A)
            authority = (self.intermediates if intermediate else self.roots)[authority_name]
            dns_name = "*.millbrook.example" if wildcard else names.NAME
            if served == "wrong_name":
                dns_name = "billing.millbrook.example"
            start, end = self.now - HOUR, self.now + 72 * HOUR
            if served == "expired":
                start, end = self.now - 100 * 24 * HOUR, self.now - 10 * 24 * HOUR
            if served == "samekey":
                private = self.leaf("genuine", key, intermediate, wildcard).key
            else:
                private = _new_key(key)
            made = self.issue(authority, dns_name, private, ExtendedKeyUsageOID.SERVER_AUTH, start, end)
            self._leaves[ident] = made
            return made

    def issued(self, served, key="ec", intermediate=False, wildcard=False):
        """The certificate of that kind if one was made, else None."""
        return self._leaves.get((served, key, intermediate, wildcard))

    def buyer(self, name=names.BUYER):
        with self._lock:
            ident = ("client", name)
            if ident not in self._leaves:
                self._leaves[ident] = self.issue(
                    self.roots[names.AUTHORITY_A], name, _new_key("ec"), ExtendedKeyUsageOID.CLIENT_AUTH,
                    self.now - HOUR, self.now + 72 * HOUR)
            return self._leaves[ident]


class Keeper:
    """Hands out the current material and replaces it once it is 12 hours old."""

    def __init__(self, now=None):
        self._lock = threading.Lock()
        self.world = World(now)

    def current(self):
        with self._lock:
            if time.time() - self.world.made >= LIFETIME:
                old = self.world
                old.previous = None
                self.world = World(previous=old)
            return self.world


def make_world():
    return World()
