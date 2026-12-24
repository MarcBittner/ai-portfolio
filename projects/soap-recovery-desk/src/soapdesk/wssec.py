"""WS-Security 1.1 style signing and checking: X.509 token, XML signature over Timestamp and Body."""

import base64
import hashlib
import uuid
from datetime import UTC, datetime, timedelta

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID
from lxml import etree

NS = {
    "soap": "http://schemas.xmlsoap.org/soap/envelope/",
    "wsse": "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd",
    "wsu": "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd",
    "ds": "http://www.w3.org/2000/09/xmldsig#",
    "h": "urn:example:health-exchange",
}
EXC_C14N = "http://www.w3.org/2001/10/xml-exc-c14n#"
RSA_SHA256 = "http://www.w3.org/2001/04/xmldsig-more#rsa-sha256"
SHA256 = "http://www.w3.org/2001/04/xmlenc#sha256"
CLOCK_SKEW = timedelta(minutes=5)


def q(tag):
    prefix, name = tag.split(":")
    return f"{{{NS[prefix]}}}{name}"


def stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_stamp(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def issue(common_name, not_before, not_after):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name)])
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(not_before)
        .not_valid_after(not_after)
        .sign(key, hashes.SHA256())
    )
    return key, cert


def thumbprint(cert):
    return cert.fingerprint(hashes.SHA256()).hex()[:16]


def write_truststore(path, certs):
    entries = [pkcs12.PKCS12Certificate(c, f"client-{thumbprint(c)}".encode()) for c in certs]
    data = pkcs12.serialize_key_and_certificates(b"server-truststore", None, None, entries,
                                                 serialization.NoEncryption())
    path.write_bytes(data)


def read_truststore(path):
    return [c.certificate for c in pkcs12.load_pkcs12(path.read_bytes(), None).additional_certs]


def _c14n(el):
    return etree.tostring(el, method="c14n", exclusive=True)


def _digest(el):
    return base64.b64encode(hashlib.sha256(_c14n(el)).digest()).decode()


def sign(operation, fields, key, cert, now, ttl=timedelta(minutes=5)):
    env = etree.Element(q("soap:Envelope"), nsmap={k: NS[k] for k in ("soap", "wsse", "wsu", "ds", "h")})
    security = etree.SubElement(etree.SubElement(env, q("soap:Header")), q("wsse:Security"))
    body = etree.SubElement(env, q("soap:Body"), {q("wsu:Id"): "Body"})
    call = etree.SubElement(body, q("h:" + operation))
    for k, v in fields.items():
        etree.SubElement(call, q("h:" + k)).text = v
    ts = etree.SubElement(security, q("wsu:Timestamp"), {q("wsu:Id"): "TS"})
    etree.SubElement(ts, q("wsu:Created")).text = stamp(now)
    etree.SubElement(ts, q("wsu:Expires")).text = stamp(now + ttl)
    token = etree.SubElement(security, q("wsse:BinarySecurityToken"), {q("wsu:Id"): "X509-" + uuid.uuid4().hex[:8]})
    token.text = base64.b64encode(cert.public_bytes(serialization.Encoding.DER)).decode()
    signature = etree.SubElement(security, q("ds:Signature"))
    info = etree.SubElement(signature, q("ds:SignedInfo"))
    etree.SubElement(info, q("ds:CanonicalizationMethod"), Algorithm=EXC_C14N)
    etree.SubElement(info, q("ds:SignatureMethod"), Algorithm=RSA_SHA256)
    for ref_id, el in (("TS", ts), ("Body", body)):
        ref = etree.SubElement(info, q("ds:Reference"), URI="#" + ref_id)
        etree.SubElement(ref, q("ds:DigestMethod"), Algorithm=SHA256)
        etree.SubElement(ref, q("ds:DigestValue")).text = _digest(el)
    value = key.sign(_c14n(info), padding.PKCS1v15(), hashes.SHA256())
    etree.SubElement(signature, q("ds:SignatureValue")).text = base64.b64encode(value).decode()
    return etree.tostring(env, pretty_print=False)


class Fault(Exception):
    def __init__(self, code, reason, checks):
        super().__init__(reason)
        self.code, self.reason, self.checks = code, reason, checks


def verify(xml, truststore, now):
    """Return (operation, fields, checks); raise Fault at the first failed check."""
    checks = []

    def check(name, ok, detail, code):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Fault(code, detail, checks)

    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    try:
        env = etree.fromstring(xml, parser)
        security = env.find("soap:Header/wsse:Security", NS)
        ts = security.find("wsu:Timestamp", NS)
        body = env.find("soap:Body", NS)
        info = security.find("ds:Signature/ds:SignedInfo", NS)
        cert = x509.load_der_x509_certificate(base64.b64decode(security.find("wsse:BinarySecurityToken", NS).text))
        created = parse_stamp(ts.findtext("wsu:Created", namespaces=NS))
        expires = parse_stamp(ts.findtext("wsu:Expires", namespaces=NS))
        value = base64.b64decode(security.findtext("ds:Signature/ds:SignatureValue", namespaces=NS))
        refs = {r.get("URI"): r.findtext("ds:DigestValue", namespaces=NS) for r in info.findall("ds:Reference", NS)}
        call = body[0]
    except (etree.XMLSyntaxError, AttributeError, TypeError, ValueError, IndexError):
        check("Message has a WS-Security header", False, "The security header is missing or unreadable.",
              "wsse:InvalidSecurity")

    mark = thumbprint(cert)
    cn = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value
    check("Certificate is in the server truststore", mark in {thumbprint(c) for c in truststore},
          f"{cn} ({mark}) " + ("is trusted." if mark in {thumbprint(c) for c in truststore}
                               else "is not in the server truststore."), "wsse:FailedAuthentication")
    start, end = cert.not_valid_before_utc, cert.not_valid_after_utc
    check("Certificate is inside its validity dates", start <= now <= end,
          f"{cn} ({mark}) is valid from {stamp(start)} to {stamp(end)}.", "wsse:FailedCheck")
    check("Timestamp is current", created - CLOCK_SKEW <= now <= expires,
          f"Sent {stamp(created)}, expires {stamp(expires)}, server time {stamp(now)}.", "wsu:MessageExpired")
    for ref_id, el in (("TS", ts), ("Body", body)):
        check(f"{'Timestamp' if ref_id == 'TS' else 'Body'} matches its signed digest", refs.get("#" + ref_id) == _digest(el),
              "Digest matches." if refs.get("#" + ref_id) == _digest(el) else "Content changed after signing.",
              "wsse:FailedCheck")
    try:
        cert.public_key().verify(value, _c14n(info), padding.PKCS1v15(), hashes.SHA256())
        signed = True
    except InvalidSignature:
        signed = False
    check("Signature verifies with the certificate", signed,
          "RSA-SHA256 signature is good." if signed else "Signature does not verify.", "wsse:FailedCheck")
    fields = {etree.QName(c).localname: c.text or "" for c in call}
    return etree.QName(call).localname, fields, checks


def response(operation, fields):
    env = etree.Element(q("soap:Envelope"), nsmap={k: NS[k] for k in ("soap", "h")})
    call = etree.SubElement(etree.SubElement(env, q("soap:Body")), q("h:" + operation + "Response"))
    for k, v in fields.items():
        etree.SubElement(call, q("h:" + k)).text = v
    return etree.tostring(env)


def fault_xml(code, reason):
    env = etree.Element(q("soap:Envelope"), nsmap={k: NS[k] for k in ("soap", "wsse", "wsu")})
    fault = etree.SubElement(etree.SubElement(env, q("soap:Body")), q("soap:Fault"))
    etree.SubElement(fault, "faultcode").text = code
    etree.SubElement(fault, "faultstring").text = reason
    return etree.tostring(env)
