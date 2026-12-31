"""Invented event and logs. Addresses come from the documentation ranges and .example names."""
import hashlib
import json

AS_OF = "2026-12-30"


def _h(seed: str) -> str:
    return hashlib.sha256(seed.encode()).hexdigest()


def _attr(n, kind, value, seen, to_ids=True, comment="", tags=()):
    return {"id": str(n), "type": kind, "value": value, "to_ids": to_ids, "last_seen": f"{seen}T00:00:00+00:00",
            "comment": comment, "Tag": [{"name": t} for t in tags]}


DROPPER = _h("invented dropper")
EMPTY = hashlib.sha256(b"").hexdigest()

ATTRIBUTES = [
    _attr(1, "ip-dst", "203.0.113.45", "2026-12-28", comment="Command server"),
    _attr(2, "domain", "update-cdn.badhost.example", "2026-12-27", comment="Payload staging"),
    _attr(3, "url", "http://files.badhost.example/inv/loader.bin", "2026-12-21", comment="First stage"),
    _attr(4, "sha256", DROPPER, "2026-12-15", comment="Dropper"),
    _attr(5, "ip-dst", "8.8.8.8", "2026-12-29", comment="Seen in sandbox traffic"),
    _attr(6, "ip-dst", "10.20.4.17", "2026-12-29", comment="Victim host, copied from a report"),
    _attr(7, "domain", "microsoft.com", "2026-12-26", comment="Connectivity check by the sample"),
    _attr(8, "sha256", EMPTY, "2026-12-26", comment="Dropped file"),
    _attr(9, "ip-dst", "198.51.100.7", "2026-05-02", comment="Old proxy"),
    _attr(10, "domain", "research-blog.example", "2026-12-20", to_ids=False, comment="Write-up of the campaign"),
    _attr(11, "ip-dst", "203.0.113.45", "2026-12-28", comment="Same server, second report"),
    _attr(12, "domain", "mail.partner-gov.example", "2026-12-22", comment="Spoofed sender domain",
          tags=['admiralty-scale:source-reliability="f"']),
    _attr(13, "ip-dst", "192.0.2.200", "2026-12-24", comment="Shared by a partner", tags=["tlp:red"]),
    _attr(14, "md5", "not-a-hash", "2026-12-24", comment="Typed by hand"),
    _attr(15, "domain", "login.secure-portal.example", "2026-12-18", comment="Credential page"),
]

SAMPLE = {"Event": {"info": "Invented campaign: invoice lure against a ministry network", "Attribute": ATTRIBUTES}}
SAMPLE_JSON = json.dumps(SAMPLE, indent=1)


def logs() -> list[tuple[str, str]]:
    """One invented day: (source kind, value seen). Ordinary traffic plus a few real hits."""
    rows = [("ip", "8.8.8.8")] * 412 + [("domain", "microsoft.com")] * 188 + [("ip", "10.20.4.17")] * 96
    rows += [("sha256", EMPTY)] * 31 + [("ip", "198.51.100.7")] * 9 + [("domain", "research-blog.example")] * 4
    rows += [("ip", "203.0.113.45")] * 6 + [("domain", "update-cdn.badhost.example")] * 3
    rows += [("url", "http://files.badhost.example/inv/loader.bin")] * 2 + [("sha256", DROPPER)]
    rows += [("domain", "login.secure-portal.example")] * 2
    return rows
