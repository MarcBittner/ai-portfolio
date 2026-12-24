"""Writes src/darksite/sample.json: real certificates and CRLs of an invented network. The private keys are thrown away."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

PEM = serialization.Encoding.PEM


def at(day: str) -> datetime:
    return datetime.fromisoformat(day).replace(tzinfo=UTC)


def name(cn: str) -> x509.Name:
    return x509.Name(
        [x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Sample Network"), x509.NameAttribute(NameOID.COMMON_NAME, cn)]
    )


class Authority:
    def __init__(self, cn: str, start: str, end: str, curve=None):
        self.key = ec.generate_private_key(curve or ec.SECP384R1())
        self.name = name(cn)
        self.cert = self._sign(self.name, self.key.public_key(), start, end, True)

    def _sign(self, subject, public, start, end, ca, digest=None):
        usage = dict.fromkeys(
            [
                "digital_signature",
                "content_commitment",
                "key_encipherment",
                "data_encipherment",
                "key_agreement",
                "key_cert_sign",
                "crl_sign",
                "encipher_only",
                "decipher_only",
            ],
            False,
        )
        usage |= {"key_cert_sign": True, "crl_sign": True} if ca else {"digital_signature": True}
        return (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(self.name)
            .public_key(public)
            .serial_number(x509.random_serial_number())
            .not_valid_before(at(start))
            .not_valid_after(at(end))
            .add_extension(x509.BasicConstraints(ca=ca, path_length=0 if ca else None), True)
            .add_extension(x509.KeyUsage(**usage), True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(public), False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(self.key.public_key()), False)
            .sign(self.key, digest or hashes.SHA384())
        )

    def gateway(self, cn, start, end, curve=None, digest=None):
        return self._sign(name(cn), ec.generate_private_key(curve or ec.SECP384R1()).public_key(), start, end, False, digest)

    def crl(self, start, days=30, revoked=()):
        b = (
            x509.CertificateRevocationListBuilder()
            .issuer_name(self.name)
            .last_update(at(start))
            .next_update(at(start) + timedelta(days=days))
        )
        b = b.add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(self.key.public_key()), False).add_extension(
            x509.CRLNumber(int(start.replace("-", ""))), False
        )
        for serial in revoked:
            b = b.add_revoked_certificate(
                x509.RevokedCertificateBuilder().serial_number(serial).revocation_date(at("2026-12-01")).build()
            )
        return b.sign(self.key, hashes.SHA384())


def pem(*items) -> str:
    return "".join(i.public_bytes(PEM).decode() for i in items)


def build() -> dict:
    outer = Authority("OUTER-CA-1", "2022-04-20", "2027-04-20")
    inner = Authority("INNER-CA-1", "2024-05-01", "2029-05-01")
    lost = outer.gateway("SPARE-OUT", "2026-03-01", "2027-03-01")

    def gateway(cn, ca, start, end, crl, trusts=None, **kind):
        site, _, side = cn.partition("-")
        return {
            "name": cn,
            "site": site,
            "tunnel": "outer" if side == "OUT" else "inner",
            "crl_check": "strict",
            "crl_by": "hand" if site == "RIDGE" else "itself",
            "certificate": pem(ca.gateway(cn, start, end, **kind)),
            "trusts": pem(*(trusts or [ca.cert])),
            "crls": pem(ca.crl(crl, revoked=[lost.serial_number] if ca is outer else [])),
        }

    return {
        "today": "2027-01-11",
        "hub": "HUB",
        "sites": [
            {"name": "HUB", "access": "staffed", "lead_days": 0},
            {"name": "CEDAR", "access": "tunnel", "lead_days": 0},
            {"name": "FLINT", "access": "tunnel", "lead_days": 0},
            {"name": "RIDGE", "access": "visit", "lead_days": 21},
        ],
        "gateways": [
            gateway("HUB-OUT", outer, "2026-08-30", "2027-08-30", "2027-01-08"),
            gateway("HUB-IN", inner, "2026-11-20", "2027-11-20", "2027-01-08", trusts=[inner.cert, outer.cert]),
            gateway("CEDAR-OUT", outer, "2026-03-02", "2027-03-02", "2027-01-08"),
            gateway("CEDAR-IN", inner, "2026-12-01", "2027-12-01", "2027-01-08"),
            gateway("FLINT-OUT", outer, "2026-09-14", "2027-09-14", "2027-01-08"),
            gateway("FLINT-IN", inner, "2026-06-15", "2027-06-15", "2027-01-08", curve=ec.SECP256R1(), digest=hashes.SHA256()),
            gateway("RIDGE-OUT", outer, "2026-10-01", "2027-10-01", "2027-01-10"),
            gateway("RIDGE-IN", inner, "2026-09-22", "2027-09-22", "2027-01-10"),
        ],
    }


if __name__ == "__main__":
    out = Path(__file__).parent.parent / "src/darksite/sample.json"
    out.write_text(json.dumps(build(), indent=1) + "\n")
    print(out, out.stat().st_size)
