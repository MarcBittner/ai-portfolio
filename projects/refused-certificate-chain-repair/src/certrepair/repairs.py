"""openssl's error number -> one plain sentence and the commands an administrator would type.

Only names that passed safe_name() reach a command: a certificate's own text is never copied in.
"""

import ipaddress
import re

LABEL = r"[A-Za-z0-9_]([A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?"
NAME = re.compile(rf"(\*\.)?{LABEL}(\.{LABEL})*")


def is_ip(text: str) -> bool:
    try:
        ipaddress.ip_address(text)
    except ValueError:
        return False
    return "%" not in text


def safe_name(text: str) -> bool:
    return is_ip(text) or (len(text) <= 253 and NAME.fullmatch(text) is not None)


def _request(names: list[str], new_key_file: str = "server") -> dict:
    """A new certificate request with openssl, and with certreq for AD CS."""
    first = names[0]
    openssl_san = ",".join(("IP:" if is_ip(n) else "DNS:") + n for n in names)
    inf_san = "".join(
        f'_continue_ = "{"ipaddress" if is_ip(n) else "dns"}={n}&"\n' for n in names
    )
    return {
        "openssl": (
            "openssl req -new -newkey rsa:2048 -nodes \\\n"
            f"  -keyout {new_key_file}.key -out {new_key_file}.csr \\\n"
            f'  -subj "/CN={first[:64]}" \\\n'
            f'  -addext "subjectAltName={openssl_san}" \\\n'
            '  -addext "extendedKeyUsage=serverAuth"\n'
            f"# send {new_key_file}.csr to your certificate authority, install what it returns"
        ),
        "microsoft": (
            "; save as request.inf\n[NewRequest]\n"
            f'Subject = "CN={first[:64]}"\nKeyLength = 2048\nMachineKeySet = TRUE\n'
            '[Extensions]\n2.5.29.17 = "{text}"\n'
            f"{inf_san}"
            "[EnhancedKeyUsageExtension]\nOID = 1.3.6.1.5.5.7.3.1\n"
            "[RequestAttributes]\nCertificateTemplate = WebServer\n\n; then, at a command prompt:\n"
            "certreq -new request.inf server.req\n"
            "certreq -submit server.req server.cer\n"
            "certreq -accept server.cer"
        ),
    }


def _look() -> dict:
    return {
        "openssl": "openssl x509 -in server.pem -noout -text",
        "microsoft": "certutil -verify -urlfetch server.cer",
    }


def explain(code: int, depth: int, facts: dict) -> tuple[str, dict, str]:
    """Return (meaning, commands, what applying the repair does)."""
    who, names, asked = facts["who"], facts["names"], facts["asked"]
    if code in (2, 20, 21):
        issuer = facts["issuer"]
        meaning = (f"“{who}” was signed by “{issuer}”, and the checker has no certificate for "
                   f"“{issuer}”, so it cannot follow the signatures any further.")
        commands = {
            "openssl": ("cat server.pem intermediate.pem > fullchain.pem\n"
                        "# set the server to send fullchain.pem, not server.pem alone"),
            "microsoft": ("# on the server, then restart the service\n"
                          "certutil -addstore -f CA intermediate.cer"),
        }
        return meaning, commands, "The server now sends the middle certificate with its own."
    if code == 19:
        return (
            "The chain ends at a root certificate that the computer doing the check has not been told to trust.",
            {"openssl": ("sudo cp root.pem /usr/local/share/ca-certificates/private-root.crt\n"
                         "sudo update-ca-certificates"),
             "microsoft": ("certutil -addstore -f Root root.cer\n"
                           "# for every domain member: certutil -dspublish -f root.cer RootCA")},
            "The check now trusts the root you pasted.",
        )
    if code == 18:
        return ("The server signed its own certificate, so nobody the client trusts vouches "
                "for it."), _request(names), ""
    if code == 10:
        meaning = f"The certificate of “{who}” ran out on {facts['valid_to']}."
        if depth:
            return meaning + " It belongs to a certificate authority, which has to renew it.", {
                "openssl": "openssl x509 -in intermediate.pem -noout -subject -enddate",
                "microsoft": "certutil -addstore -f CA renewed-intermediate.cer",
            }, ""
        return meaning, _request(names), "The server now has a renewed certificate."
    if code == 9:
        return (f"The certificate of “{who}” is not valid before {facts['valid_from']}; "
                "check the clock on both machines."), _look(), ""
    if code in (62, 64):
        listed = ", ".join(facts["cert_names"]) or "no name at all"
        return (
            f"The certificate was issued for {listed}, but the client asked for {asked}.",
            _request([asked, *[n for n in names if n != asked]]),
            f"The new certificate also lists {asked}.",
        )
    if code == 26:
        return (
            "The certificate's list of allowed uses does not include being a server.",
            _request(names), "The new certificate is allowed for server use.",
        )
    if code == 23:
        return (
            ("The issuer has withdrawn this certificate: its serial number is on the "
             "issuer's list of withdrawn certificates (CRL)."),
            _request(names, "server-new"),
            "The server now has a new certificate and a new key.",
        )
    return ("openssl refused the chain for the reason above; this page has no plainer sentence "
            "or specific repair for it."), _look(), ""
