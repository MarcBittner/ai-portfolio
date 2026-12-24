"""Real X.509 certificates and CRLs: read, checked and, for the lab CAs only, issued."""
import hashlib
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import ExtensionOID, NameOID

from .model import InputError

BLOCK = re.compile(
    r"(?:^#\s*(local|ca)\s+(\S+)[^\n]*\n)?(-----BEGIN ([A-Z0-9 ]+)-----.*?-----END \4-----)", re.DOTALL | re.MULTILINE)


@dataclass
class Store:
    """The certificates on one box, by the label its config uses."""
    local: dict[str, x509.Certificate] = field(default_factory=dict)
    ca: dict[str, x509.Certificate] = field(default_factory=dict)


def read_store(text: str) -> Store:
    s = Store()
    for kind, label, pem, what in BLOCK.findall(text):
        if "PRIVATE KEY" in what:
            raise InputError("This text holds a private key. Remove it: only certificates are needed")
        if what != "CERTIFICATE":
            raise InputError(f"A {what.lower()} block is not a certificate")
        if not kind:
            raise InputError("Each certificate needs a line above it: '# local LABEL' or '# ca LABEL'")
        try:
            cert = x509.load_pem_x509_certificate(pem.encode())
            cert.extensions  # noqa: B018  Extensions are parsed lazily, and a bad one must fail here.
            cert.public_key()
        except Exception:  # noqa: BLE001  The library raises several unrelated types for damaged input.
            raise InputError(f"The certificate '{label}' cannot be read") from None
        getattr(s, kind)[label] = cert
    if "-----BEGIN" in text and len(BLOCK.findall(text)) != text.count("-----BEGIN"):
        raise InputError("A certificate block has no matching END line")
    return s


def read_crls(text: str) -> list[x509.CertificateRevocationList]:
    out = []
    for _, _, pem, what in BLOCK.findall(text):
        if what != "X509 CRL":
            raise InputError("The CRL box takes only X509 CRL blocks")
        try:
            crl = x509.load_pem_x509_crl(pem.encode())
            if crl.next_update_utc is None:
                raise ValueError
        except Exception:  # noqa: BLE001
            raise InputError("A CRL cannot be read, or has no next-update time") from None
        out.append(crl)
    if text.count("-----BEGIN") != len(out):
        raise InputError("A CRL block has no matching END line")
    return out


def cn(name: x509.Name) -> str:
    got = name.get_attributes_for_oid(NameOID.COMMON_NAME)
    return str(got[0].value) if got else name.rfc4514_string()


def ca_id(cert: x509.Certificate) -> bytes:
    """Two CA certificates with the same key are the same CA."""
    return cert.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)


def issued_by(cert: x509.Certificate, ca: x509.Certificate) -> bool:
    try:
        cert.verify_directly_issued_by(ca)
        return True
    except (ValueError, TypeError, InvalidSignature):
        return False


def crl_of(crls: list, ca: x509.Certificate, when: datetime):
    """The newest CRL that this CA signed and that had been published by then."""
    def signed(c) -> bool:
        try:
            return c.issuer == ca.subject and c.is_signature_valid(ca.public_key())
        except (TypeError, ValueError):
            return False
    ours = [c for c in crls if signed(c)]
    return max((c for c in ours if c.last_update_utc <= when), key=lambda c: c.last_update_utc, default=None)


def cdp(cert: x509.Certificate) -> str | None:
    try:
        ext = cert.extensions.get_extension_for_oid(ExtensionOID.CRL_DISTRIBUTION_POINTS).value
    except x509.ExtensionNotFound:
        return None
    return next((n.value for p in ext for n in p.full_name or [] if n.value.startswith("http")), None)


def names(cert: x509.Certificate) -> list[str]:
    try:
        return cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)
    except x509.ExtensionNotFound:
        return []


def key_kind(cert: x509.Certificate) -> tuple[str, str, bool]:
    """(ecdsa or rsa, readable size, whether the approved suite allows it)."""
    k = cert.public_key()
    if isinstance(k, ec.EllipticCurvePublicKey):
        return "ecdsa", f"EC {k.curve.name}", k.curve.name == "secp384r1"
    if isinstance(k, rsa.RSAPublicKey):
        return "rsa", f"RSA {k.key_size}", k.key_size >= 3072
    return "other", type(k).__name__, False


def strong_hash(cert: x509.Certificate) -> tuple[str, bool]:
    h = cert.signature_hash_algorithm
    return (h.name, h.name in ("sha384", "sha512")) if h else ("none", False)


# The lab CAs sign nothing outside this demo. Their keys are worked out from a public label, so a
# restarted server can still issue under the CA certificates a visitor's browser holds.
def lab_key(label: str) -> ec.EllipticCurvePrivateKey:
    n = int.from_bytes(hashlib.sha384(b"double-tunnel lab " + label.encode()).digest()[:47], "big")
    return ec.derive_private_key(n, ec.SECP384R1())


LAB_CAS = ("Lab Outer CA", "Lab Inner CA")


def lab_ca_key(ca: x509.Certificate) -> ec.EllipticCurvePrivateKey | None:
    for label in LAB_CAS:
        key = lab_key(label)
        if key.public_key() == ca.public_key():
            return key
    return None


def _name(text: str) -> x509.Name:
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, text)])


def make_ca(label: str, start: datetime) -> x509.Certificate:
    key = lab_key(label)
    return (x509.CertificateBuilder().subject_name(_name(label)).issuer_name(_name(label)).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(start)
            .not_valid_after(start + timedelta(days=3650))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True).sign(key, hashes.SHA384()))


def issue(ca: x509.Certificate, host: str, url: str | None, start: datetime, days: int = 365, serial: int | None = None):
    key = lab_ca_key(ca)
    if not key:
        raise InputError("Only the lab CAs can issue here")
    b = (x509.CertificateBuilder().subject_name(_name(host)).issuer_name(ca.subject)
         .public_key(lab_key(f"{host} {cn(ca.subject)}").public_key())
         .serial_number(serial or x509.random_serial_number())
         .not_valid_before(start).not_valid_after(start + timedelta(days=days))
         .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
         .add_extension(x509.SubjectAlternativeName([x509.DNSName(host)]), critical=False))
    if url:
        point = x509.DistributionPoint([x509.UniformResourceIdentifier(url)], None, None, None)
        b = b.add_extension(x509.CRLDistributionPoints([point]), critical=False)
    return b.sign(key, hashes.SHA384())


def make_crl(ca: x509.Certificate, start: datetime, days: int, revoked: tuple[int, ...] = ()):
    b = (x509.CertificateRevocationListBuilder().issuer_name(ca.subject).last_update(start)
         .next_update(start + timedelta(days=days)))
    for serial in revoked:
        b = b.add_revoked_certificate(
            x509.RevokedCertificateBuilder().serial_number(serial).revocation_date(start).build())
    return b.sign(lab_ca_key(ca), hashes.SHA384())


def pem(thing) -> str:
    return thing.public_bytes(serialization.Encoding.PEM).decode()


def noon(day) -> datetime:
    return datetime(day.year, day.month, day.day, 12, tzinfo=UTC)
