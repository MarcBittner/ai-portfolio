"""Run `openssl verify` on a certificate set and say where the chain breaks."""

import functools
import re
import shlex
import subprocess
import tempfile
import warnings
from pathlib import Path

from cryptography import x509
from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.x509.oid import NameOID

from .make_sets import SAMPLES
from .repairs import explain, is_ip, safe_name

PUBLIC_ROOTS = Path("/etc/ssl/certs/ca-certificates.crt")
MAX_TEXT = 60_000
MAX_CERTS = 10
MAX_CRLS = 2
BLOCK = re.compile(r"-----BEGIN (CERTIFICATE|X509 CRL)-----.*?-----END \1-----", re.DOTALL)
ERROR = re.compile(r"error (\d+) at (\d+) depth lookup: ?(.*)")


class Refused(ValueError):
    """The input is not checked. The message is shown to the visitor and never quotes it."""


def _load_all(pem: str) -> tuple[list, list]:
    certs, crls = [], []
    for match in BLOCK.finditer(pem):
        block = match.group(0).encode()
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                if match.group(1) == "CERTIFICATE":
                    cert = x509.load_pem_x509_certificate(block)
                    _describe(cert)  # a malformed field fails here, not halfway through
                    certs.append(cert)
                else:
                    crls.append(x509.load_pem_x509_crl(block))
        except Exception as exc:
            raise Refused("One of the blocks is not a readable certificate or CRL.") from exc
    return certs, crls


def _common_name(name: x509.Name) -> str:
    found = name.get_attributes_for_oid(NameOID.COMMON_NAME)
    return str(found[0].value) if found else (name.rfc4514_string() or "(no name)")


def _alt_names(cert) -> list[str]:
    try:
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except x509.ExtensionNotFound:
        return []
    return san.get_values_for_type(x509.DNSName) + [
        str(ip) for ip in san.get_values_for_type(x509.IPAddress)
    ]


def _is_ca(cert) -> bool:
    try:
        return cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
    except x509.ExtensionNotFound:
        return False


def _describe(cert) -> dict:
    return {
        "name": _common_name(cert.subject),
        "issuer": _common_name(cert.issuer),
        "valid_from": cert.not_valid_before_utc.strftime("%d %b %Y"),
        "valid_to": cert.not_valid_after_utc.strftime("%d %b %Y"),
        "names": _alt_names(cert),
    }


def _signed_by(cert, issuer) -> bool:
    if cert.issuer != issuer.subject:
        return False
    try:
        cert.verify_directly_issued_by(issuer)
    except (ValueError, TypeError, InvalidSignature, UnsupportedAlgorithm):
        return False
    return True


@functools.lru_cache(maxsize=1)
def _public_roots() -> tuple:
    text = PUBLIC_ROOTS.read_bytes()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return tuple(x509.load_pem_x509_certificates(text))


def _path(leaf, sent: list, trusted: list) -> list[dict]:
    """The chain from the server upwards, as far as the certificates at hand reach."""
    nodes, current, origin = [], leaf, "the server's own"
    while current is not None and len(nodes) <= MAX_CERTS:
        root = current.subject == current.issuer
        role = "Server" if not nodes else "Root" if root else "Middle"
        nodes.append({**_describe(current), "role": role, "origin": origin,
                      "missing": False, "broken": False})
        if root:
            return nodes
        # trusted first, as openssl builds the path
        pool = [(c, "trusted here") for c in trusted] + [(c, "sent with it") for c in sent]
        # a name match with a bad signature is still drawn, so openssl's complaint has a place
        found = next((p for p in pool if p[0] != current and _signed_by(current, p[0])), None)
        found = found or next(
            (p for p in pool if p[0] != current and p[0].subject == current.issuer), None)
        if found is None:
            nodes.append({"name": _common_name(current.issuer), "role": "Middle",
                          "origin": "not there", "missing": True, "broken": False})
            return nodes
        current, origin = found
    return nodes


def _verify(argv: list[str], cwd: Path) -> tuple[int, str]:
    try:
        run = subprocess.run(argv, check=False, cwd=cwd, capture_output=True, text=True, errors="replace",
                             timeout=10, env={"PATH": "/usr/local/bin:/usr/bin:/bin"})
    except subprocess.TimeoutExpired as exc:
        raise Refused("openssl took longer than 10 seconds on this input.") from exc
    return run.returncode, (run.stderr + run.stdout).strip()[:4000]


def _judge(argv, cwd, chain, leaf, asked) -> dict:
    status, output = _verify(argv, cwd)
    result = {"ok": status == 0, "command": shlex.join(argv), "openssl_output": output,
              "chain": chain, "error": None, "meaning": "", "repair": None, "change": ""}
    if status == 0:
        result["meaning"] = ("openssl followed every signature from the server to a trusted "
                             "root and found nothing to refuse.")
        return result
    match = ERROR.search(output)
    if not match:
        raise Refused("openssl could not check this input.")
    code, depth = int(match[1]), int(match[2])
    position = depth + 1 if code in (2, 20, 21) else depth
    position = min(position, len(chain) - 1)
    chain[position]["broken"] = True
    at = chain[min(depth, len(chain) - 1)]
    cert_names = _alt_names(leaf)
    usable = [n for n in cert_names if safe_name(n)]
    common = _common_name(leaf.subject)
    names = usable or ([common] if safe_name(common) else [asked or "SERVER_NAME"])
    facts = {"who": at["name"], "issuer": at.get("issuer", ""), "names": names[:5],
             "cert_names": usable, "asked": asked, "valid_to": at.get("valid_to", ""),
             "valid_from": at.get("valid_from", "")}
    result["error"] = {"code": code, "depth": depth, "text": match[3].strip()}
    result["meaning"], result["repair"], result["change"] = explain(code, depth, facts)
    return result


def _options(asked: str) -> list[str]:
    name = ["-verify_ip" if is_ip(asked) else "-verify_hostname", asked] if asked else []
    return ["-purpose", "sslserver", *name, "-show_chain", "server.pem"]


def check_sample(sets: Path, sample: str, repaired: bool) -> dict:
    if sample not in SAMPLES:
        raise Refused("There is no sample of that name.")
    folder = Path(sets) / sample / ("fixed" if repaired else "broken")
    asked = SAMPLES[sample]
    leaf = _load_all((folder / "server.pem").read_text())[0][0]
    root = _load_all((folder / "root.pem").read_text())[0][0]
    middle = folder / "intermediate.pem"
    sent = _load_all(middle.read_text())[0] if middle.exists() else []
    chain = _path(leaf, sent, [root])
    if chain[-1]["missing"]:  # the root is in the trust store even when nothing leads to it
        chain.append({**_describe(root), "role": "Root", "origin": "trusted here",
                      "missing": False, "broken": False})
    argv = ["openssl", "verify", "-trusted", "root.pem"]
    argv += ["-untrusted", "intermediate.pem"] if sent else []
    argv += ["-CRLfile", "crl.pem", "-crl_check", *_options(asked)]
    result = _judge(argv, folder, chain, leaf, asked)
    result.update(asked=asked, can_trust_root=False, notes=[
        "The client trusts one root here: Example Root CA. All names are made up.",
    ])
    if repaired:
        result["notes"].append("The replacement files were issued by the same made-up CA when "
                               "the app was built.")
    return result


def check_pasted(pem: str, hostname: str, trust_root: bool) -> dict:
    if "private key" in pem.lower():
        raise Refused("This text holds a private key. It was refused before anything was parsed "
                      "or stored. Never paste a private key into a web page; paste certificates only.")
    if len(pem) > MAX_TEXT:
        raise Refused(f"The text is longer than {MAX_TEXT} characters.")
    asked = hostname.strip().rstrip(".")
    if asked and (not safe_name(asked) or asked.startswith("*")):
        raise Refused("The server name must look like app01.corp.example or 10.0.0.5.")
    certs, crls = _load_all(pem)
    if not certs:
        raise Refused("No certificate found. Paste text that starts with "
                      "-----BEGIN CERTIFICATE-----.")
    if len(certs) > MAX_CERTS or len(crls) > MAX_CRLS:
        raise Refused(f"At most {MAX_CERTS} certificates and {MAX_CRLS} CRLs at a time.")

    leaf = next((c for c in certs if not _is_ca(c)), certs[0])
    others = [c for c in certs if c != leaf]
    own_roots = [c for c in others if c.subject == c.issuer] if trust_root else []
    public = list(_public_roots())

    def to_pem(items) -> str:
        return "".join(c.public_bytes(serialization.Encoding.PEM).decode() for c in items)

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "server.pem").write_text(to_pem([leaf]))
        trust = str(PUBLIC_ROOTS)
        if own_roots:
            trust = "trusted.pem"
            (work / trust).write_text(PUBLIC_ROOTS.read_text() + "\n" + to_pem(own_roots))
        argv = ["openssl", "verify", "-CAfile", trust, "-no-CApath", "-no-CAstore"]
        if others:
            (work / "intermediate.pem").write_text(to_pem(others))
            argv += ["-untrusted", "intermediate.pem"]
        if crls:
            (work / "crl.pem").write_text(to_pem(crls))
            argv += ["-CRLfile", "crl.pem", "-crl_check"]
        argv += _options(asked)
        result = _judge(argv, work, _path(leaf, others, public + own_roots), leaf, asked)

    code = result["error"]["code"] if result["error"] else None
    result.update(asked=asked, can_trust_root=code == 19, notes=[
        f"Trusted here: the {len(public)} public roots in this server's operating system"
        + (" and the root you pasted." if own_roots else "."),
    ])
    if not crls:
        result["notes"].append("Withdrawal was not checked: no CRL was pasted, and this page "
                               "connects to no other server.")
    if not asked:
        result["notes"].append("The server name was not checked: none was typed.")
    return result
