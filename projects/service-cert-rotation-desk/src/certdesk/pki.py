"""A real, throwaway PKI: keys and certificates are generated in memory at start-up."""
from __future__ import annotations

import datetime as dt
import os
import ssl
import tempfile
from dataclasses import dataclass, field

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

DAY = dt.timedelta(days=1)


def now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


@dataclass
class Authority:
    name: str
    key: ec.EllipticCurvePrivateKey
    cert: x509.Certificate
    parent: Authority | None = None
    revoked: set[int] = field(default_factory=set)


def _name(cn: str) -> x509.Name:
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])


def authority(name: str, days: int, parent: Authority | None = None) -> Authority:
    key = ec.generate_private_key(ec.SECP256R1())
    signer = parent.key if parent else key
    builder = (x509.CertificateBuilder()
               .subject_name(_name(name))
               .issuer_name(parent.cert.subject if parent else _name(name))
               .public_key(key.public_key())
               .serial_number(x509.random_serial_number())
               .not_valid_before(now() - 400 * DAY)
               .not_valid_after(now() + days * DAY)
               .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
               .add_extension(x509.KeyUsage(True, False, False, False, False, True, True, False, False), critical=True)
               .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
               .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()), critical=False))
    return Authority(name, key, builder.sign(signer, hashes.SHA256()), parent)


def leaf(issuer: Authority, dns: str, days_left: int, lifetime: int, rsa_bits: int = 0) -> tuple[x509.Certificate, object]:
    key = rsa.generate_private_key(65537, rsa_bits) if rsa_bits else ec.generate_private_key(ec.SECP256R1())
    end = now() + days_left * DAY + dt.timedelta(hours=1)
    cert = (x509.CertificateBuilder()
            .subject_name(_name(dns))
            .issuer_name(issuer.cert.subject)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(min(end - lifetime * DAY, now() - dt.timedelta(minutes=5)))
            .not_valid_after(end)
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(dns)]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH, ExtendedKeyUsageOID.CLIENT_AUTH]), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(issuer.key.public_key()), critical=False)
            .sign(issuer.key, hashes.SHA256()))
    return cert, key


def pem(cert: x509.Certificate) -> bytes:
    return cert.public_bytes(serialization.Encoding.PEM)


def crl(ca: Authority) -> bytes:
    b = x509.CertificateRevocationListBuilder().issuer_name(ca.cert.subject).last_update(now() - DAY).next_update(now() + 7 * DAY)
    for serial in sorted(ca.revoked):
        b = b.add_revoked_certificate(x509.RevokedCertificateBuilder().serial_number(serial).revocation_date(now() - DAY).build())
    return b.sign(ca.key, hashes.SHA256()).public_bytes(serialization.Encoding.PEM)


def handshake(cert: x509.Certificate, key, chain: list[Authority], trusted: list[Authority], hostname: str,
              revocations: list[Authority] | None = None) -> dict:
    """A real TLS handshake between an in-memory client and server. `trusted` is the client's trust bundle."""
    private = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "server.pem")
        with open(path, "wb") as f:
            f.write(pem(cert) + b"".join(pem(a.cert) for a in chain) + private)
        server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server.load_cert_chain(path)
    client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    client.load_verify_locations(cadata="".join(pem(a.cert).decode() for a in trusted))
    if revocations:
        with tempfile.NamedTemporaryFile(suffix=".pem") as f:
            f.write(b"".join(crl(a) for a in revocations))
            f.flush()
            client.load_verify_locations(cafile=f.name)
        client.verify_flags |= ssl.VERIFY_CRL_CHECK_LEAF
    c_in, c_out, s_in, s_out = (ssl.MemoryBIO() for _ in range(4))
    c = client.wrap_bio(c_in, c_out, server_hostname=hostname)
    s = server.wrap_bio(s_in, s_out, server_side=True)
    done_c = done_s = False
    try:
        for _ in range(10):
            if not done_c:
                try:
                    c.do_handshake()
                    done_c = True
                except ssl.SSLWantReadError:
                    pass
            s_in.write(c_out.read())
            if not done_s:
                try:
                    s.do_handshake()
                    done_s = True
                except ssl.SSLWantReadError:
                    pass
            c_in.write(s_out.read())
            if done_c and done_s:
                return {"ok": True, "detail": f"{c.version()} handshake verified for {hostname}"}
    except ssl.SSLCertVerificationError as e:
        return {"ok": False, "detail": e.verify_message}
    except ssl.SSLError as e:
        return {"ok": False, "detail": e.reason or str(e)}
    return {"ok": False, "detail": "handshake did not complete"}
