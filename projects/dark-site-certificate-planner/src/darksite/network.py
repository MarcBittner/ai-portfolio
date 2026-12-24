"""Reads the network with its real certificates and CRLs. Signatures are verified once, here."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from typing import Annotated, Literal

from cryptography import x509
from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from pydantic import BaseModel, ConfigDict, Field


class InputError(ValueError):
    """The input cannot be used. The text says where and why."""


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


Name = Annotated[str, Field(min_length=1, max_length=40, pattern=r"^[\w .-]+$")]
Pem = Annotated[str, Field(max_length=40_000)]


class SiteIn(Strict):
    name: Name
    access: Literal["staffed", "tunnel", "visit"]
    lead_days: Annotated[int, Field(ge=0, le=120)] = 0


class GatewayIn(Strict):
    name: Name
    site: Name
    tunnel: Literal["outer", "inner"]
    crl_check: Literal["strict", "off"] = "strict"
    crl_by: Literal["itself", "hand"] = "itself"
    certificate: Pem
    trusts: Pem
    crls: Pem = ""


class NetworkIn(Strict):
    today: Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))]
    hub: Name
    sites: Annotated[list[SiteIn], Field(min_length=2, max_length=20)]
    gateways: Annotated[list[GatewayIn], Field(min_length=4, max_length=40)]


@dataclass(frozen=True)
class Cert:
    label: str
    key: str
    signer: str | None
    start: date
    end: date
    """The first day on which it no longer works."""
    serial: int = 0
    is_ca: bool = False
    weak: str | None = None


@dataclass(frozen=True)
class Crl:
    signer: str
    start: date
    end: date
    revoked: frozenset[int] = frozenset()


@dataclass(frozen=True)
class Gateway:
    name: str
    site: str
    tunnel: str
    strict: bool
    by_hand: bool
    leaf: Cert
    chain: tuple[Cert, ...]
    trusts: tuple[Cert, ...]
    crls: dict[str, Crl] = field(default_factory=dict)

    def trusting(self, ca: Cert) -> Gateway:
        return replace(self, trusts=(*self.trusts, ca))


@dataclass(frozen=True)
class Network:
    today: date
    hub: str
    sites: dict[str, SiteIn]
    gateways: dict[str, Gateway]

    def at(self, site: str, tunnel: str) -> Gateway:
        return next(g for g in self.gateways.values() if g.site == site and g.tunnel == tunnel)

    @property
    def far(self) -> list[str]:
        return [s for s in self.sites if s != self.hub]


def last_day_after(moment: datetime) -> date:
    """A day counts as dark when the item has run out before that day is over."""
    if moment.date() == date.max:  # RFC 5280: no end date
        return date.max
    return moment.date() if moment.time() < time(23, 59, 59) else moment.date() + timedelta(days=1)


def first_day(moment: datetime) -> date:
    return moment.date()


def _key(public) -> str:
    return hashlib.sha256(
        public.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    ).hexdigest()


def _label(name: x509.Name) -> str:
    found = name.get_attributes_for_oid(x509.NameOID.COMMON_NAME)
    return str(found[0].value)[:60] if found else name.rfc4514_string()[:60] or "without a name"


CURVES = {"secp256r1": "P-256", "secp224r1": "P-224", "secp192r1": "P-192"}


def _weak(c: x509.Certificate) -> str | None:
    public = c.public_key()
    if isinstance(public, ec.EllipticCurvePublicKey):
        if public.curve.key_size < 384:
            return f"its key is {CURVES.get(public.curve.name, public.curve.name)}, the rule is P-384"
    elif isinstance(public, rsa.RSAPublicKey):
        if public.key_size < 3072:
            return f"its key is RSA {public.key_size}, the rule is 3072 or more"
    else:
        return "its key type is not allowed"
    digest = c.signature_hash_algorithm
    if digest is None or digest.digest_size < hashes.SHA384.digest_size:
        return f"it is signed with {digest.name.upper() if digest else 'an unknown method'}, the rule is SHA-384"
    return None


def _certificates(text: str, where: str) -> list[x509.Certificate]:
    if "PRIVATE KEY" in text:
        raise InputError(
            f"{where}: this contains a private key. Take it out. It is not needed and should not be pasted anywhere."
        )
    if not text.strip():
        raise InputError(f"{where}: there is no certificate.")
    try:
        found = x509.load_pem_x509_certificates(text.encode())
        for c in found:
            c.public_key()
        return found[:10]
    except (ValueError, UnsupportedAlgorithm):
        raise InputError(f"{where}: this is not a PEM certificate that can be read.") from None


def _crls(text: str, where: str) -> list[x509.CertificateRevocationList]:
    blocks = re.findall(r"-----BEGIN X509 CRL-----.*?-----END X509 CRL-----", text, re.S)
    if text.strip() and not blocks:
        raise InputError(f"{where}: this is not a PEM CRL.")
    try:
        return [x509.load_pem_x509_crl(b.encode()) for b in blocks[:10]]
    except ValueError:
        raise InputError(f"{where}: this CRL cannot be read.") from None


def _is_ca(c: x509.Certificate) -> bool:
    try:
        return c.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
    except (x509.ExtensionNotFound, ValueError):
        return False


def load(raw: NetworkIn) -> Network:
    sites = {s.name: s for s in raw.sites}
    if len(sites) != len(raw.sites):
        raise InputError("Two sites have the same name.")
    if raw.hub not in sites:
        raise InputError(f"The hub {raw.hub} is not in the list of sites.")
    if len({g.name for g in raw.gateways}) != len(raw.gateways):
        raise InputError("Two gateways have the same name.")
    for s in sites:
        for tunnel in ("outer", "inner"):
            count = sum(g.site == s and g.tunnel == tunnel for g in raw.gateways)
            if count != 1:
                raise InputError(f"Site {s} has {count} {tunnel} gateways. It needs one.")
    if unknown := next((g for g in raw.gateways if g.site not in sites), None):
        raise InputError(f"Gateway {unknown.name} is at a site that is not in the list: {unknown.site}.")

    parsed = {}
    for g in raw.gateways:
        own = _certificates(g.certificate, f"{g.name}, certificate")
        trusts = _certificates(g.trusts, f"{g.name}, trusted CAs")
        if bad := next((c for c in [*own[1:], *trusts] if not _is_ca(c)), None):
            raise InputError(f"{g.name}: {_label(bad.subject)} is not a CA certificate.")
        parsed[g.name] = (own, trusts, _crls(g.crls, f"{g.name}, CRLs"))
    authorities = {c.fingerprint(hashes.SHA256()): c for own, trusts, _ in parsed.values() for c in [*own[1:], *trusts]}

    # A CA often keeps its name when it gets a new key. Then the end date tells the two apart.
    names: dict[str, str] = {}
    for ca in authorities.values():
        key, same = _key(ca.public_key()), [o for o in authorities.values() if _label(o.subject) == _label(ca.subject)]
        label = _label(ca.subject)
        if len({_key(o.public_key()) for o in same}) > 1:
            end = last_day_after(ca.not_valid_after_utc)
            label += f" (ends {end:%b} {end.day}, {end.year})"
            if label in names.values() and key not in names:
                label += f" key {key[:6]}"
        names.setdefault(key, label)

    def signer(c: x509.Certificate) -> str | None:
        for ca in authorities.values():
            try:
                c.verify_directly_issued_by(ca)
                return _key(ca.public_key())
            except (ValueError, TypeError, InvalidSignature, UnsupportedAlgorithm):
                continue
        return None

    def cert(c: x509.Certificate) -> Cert:
        return Cert(
            names.get(_key(c.public_key())) or _label(c.subject),
            _key(c.public_key()),
            signer(c),
            first_day(c.not_valid_before_utc),
            last_day_after(c.not_valid_after_utc),
            c.serial_number,
            _is_ca(c),
            _weak(c),
        )

    def crls(items) -> dict[str, Crl]:
        out: dict[str, Crl] = {}
        for item in items:
            for ca in authorities.values():
                if ca.subject == item.issuer and item.is_signature_valid(ca.public_key()):
                    key = _key(ca.public_key())
                    end = last_day_after(item.next_update_utc) if item.next_update_utc else date.max
                    one = Crl(key, first_day(item.last_update_utc), end, frozenset(r.serial_number for r in item))
                    if key not in out or out[key].start < one.start:
                        out[key] = one
                    break
        return out

    gateways = {
        g.name: Gateway(
            g.name,
            g.site,
            g.tunnel,
            g.crl_check == "strict",
            g.crl_by == "hand",
            cert(own[0]),
            tuple(map(cert, own[1:])),
            tuple(map(cert, trusts)),
            crls(lists),
        )
        for g, (own, trusts, lists) in zip(raw.gateways, parsed.values(), strict=True)
    }
    return Network(raw.today, raw.hub, sites, gateways)
