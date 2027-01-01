"""Sign in with the firm's own accounts.

The firm's sign-in system issues an OpenID Connect identity token. This checks its RS256 signature
against the public keys the firm publishes, then its issuer, audience and expiry.
"""

import base64
import hashlib
import hmac
import json
import time

from lastgood.read import Unreadable

FILE = "lastgood-signin.json"
SHA256_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")


class Refused(Unreadable):
    pass


def decode(part):
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


def verify(token, keys, issuer, audience, now=None):
    """Return the token's claims, or raise Refused."""
    try:
        head, body, signature = token.strip().split(".")
        header = json.loads(decode(head))
        if header["alg"] != "RS256":
            raise Refused("the token is not signed with RS256")
        key = next(k for k in keys["keys"] if k.get("kid") == header.get("kid") and k["kty"] == "RSA")
        n = int.from_bytes(decode(key["n"]), "big")
        e = int.from_bytes(decode(key["e"]), "big")
        size = (n.bit_length() + 7) // 8
        signed = int.from_bytes(decode(signature), "big")
        digest = SHA256_PREFIX + hashlib.sha256(f"{head}.{body}".encode()).digest()
        expected = b"\x00\x01" + b"\xff" * (size - len(digest) - 3) + b"\x00" + digest
        if size < 256 or signed >= n or not hmac.compare_digest(pow(signed, e, n).to_bytes(size, "big"), expected):
            raise Refused("the signature does not match the firm's keys")
        claims = json.loads(decode(body))
        audiences = claims["aud"] if isinstance(claims["aud"], list) else [claims["aud"]]
        if claims["iss"] != issuer:
            raise Refused("the token comes from another sign-in system")
        if audience not in audiences:
            raise Refused("the token was made for another application")
        if claims["exp"] <= (time.time() if now is None else now):
            raise Refused("the token has expired")
        claims["email"] = str(claims.get("email") or claims["sub"])
        return claims
    except Refused:
        raise
    except (ValueError, KeyError, TypeError, StopIteration, OverflowError, AttributeError):
        raise Refused("the token or the key file is not in the expected form") from None


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise Refused(f"{path}: {e.strerror}") from None


def who():
    """The signed-in account, checked again each time it is used."""
    try:
        saved = json.loads(_read(FILE))
        return verify(saved["token"], saved["keys"], saved["issuer"], saved["audience"])["email"]
    except (ValueError, KeyError, TypeError):
        raise Refused(f"{FILE} is damaged, sign in again") from None


def run(args):
    token = _read(args.token_file).strip()
    try:
        keys = json.loads(_read(args.keys))
    except ValueError:
        raise Refused(f"{args.keys} is not a key file") from None
    claims = verify(token, keys, args.issuer, args.audience)
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump({"token": token, "keys": keys, "issuer": args.issuer, "audience": args.audience}, f)
    print(f"Signed in as {claims['email']} (signature checked against {args.keys}).")
    return 0


def register(command):
    c = command("signin", "sign in with a token from the firm's own accounts", run, "TOKEN_FILE")
    c.add_argument("--keys", required=True, help="the firm's public keys (JWKS file)")
    c.add_argument("--issuer", required=True, help="the address of the firm's sign-in system")
    c.add_argument("--audience", required=True, help="the name of this application there")
