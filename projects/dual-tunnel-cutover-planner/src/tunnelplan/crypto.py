"""What two gateways will agree on, and what ESP costs in bytes. No vendor syntax here."""

from dataclasses import dataclass, field

AEAD = {"aes-gcm-256", "aes-gcm-192", "aes-gcm-128"}
IV = {"3des": 8}
BLOCK = {"3des": 8}
ICV = {None: 0, "md5": 12, "sha1": 12, "sha256": 16, "sha384": 24, "sha512": 32}

TARGET_IKE_ENCR = {"aes-gcm-256", "aes-cbc-256"}
TARGET_HASH = {"sha384", "sha512"}
TARGET_GROUPS = {15, 16, 20}
TARGET_ESP = {"aes-gcm-256"}


@dataclass
class Ike:
    name: str
    encr: set
    integ: set | None = None
    prf: set | None = None
    groups: set = field(default_factory=set)

    def __post_init__(self):
        # Lab fixtures give the hash once for an AEAD suite; it is the PRF then, never an integrity algorithm.
        if self.encr & AEAD and self.prf is None:
            self.prf, self.integ = self.integ, None

    def label(self):
        hashes = self.prf or self.integ or set()
        return f"{names(self.encr)}, {names(hashes) or 'no hash'}, group {'/'.join(map(str, sorted(self.groups)))}"

    def weak(self):
        out = [show(x) for x in sorted(self.encr - TARGET_IKE_ENCR)]
        out += [show(x) for x in sorted(((self.prf or set()) | (self.integ or set())) - TARGET_HASH)]
        return out + [f"group {g}" for g in sorted(self.groups - TARGET_GROUPS)]


@dataclass
class Esp:
    name: str
    encr: str
    integ: str | None
    mode: str = "tunnel"

    def label(self):
        return show(self.encr) + (f" with {show(self.integ)}" if self.integ else "")

    def weak(self):
        return [] if self.encr in TARGET_ESP else [self.label()]


@dataclass
class Agreement:
    ike: str | None = None
    esp: Esp | None = None
    faults: dict = field(default_factory=dict)

    @property
    def comes_up(self):
        return not {"ike", "auth", "esp"} & set(self.faults)

    @property
    def survives_rekey(self):
        return not self.faults


def show(alg):
    return {"aes-gcm-256": "AES-256-GCM", "aes-gcm-192": "AES-192-GCM", "aes-gcm-128": "AES-128-GCM",
            "aes-cbc-256": "AES-256-CBC", "aes-cbc-192": "AES-192-CBC", "aes-cbc-128": "AES-128-CBC",
            "3des": "3DES", "md5": "MD5", "sha1": "SHA-1", "sha256": "SHA-256", "sha384": "SHA-384",
            "sha512": "SHA-512", "none": "no encryption"}.get(alg, str(alg))


def names(algs):
    return "/".join(show(a) for a in sorted(algs or []))


def _meet(a, b):
    return a is None or b is None or bool(a & b)


def _ike_match(a, b):
    encr = a.encr & b.encr
    if not encr or not a.groups & b.groups:
        return None
    if not encr <= AEAD and not _meet(a.integ, b.integ):
        return None
    if not _meet(a.prf, b.prf):
        return None
    prf = a.prf & b.prf if a.prf and b.prf else a.prf or b.prf
    return f"{names(encr)}, {names(prf)}, group {max(a.groups & b.groups)}"


def negotiate(ike_a, ike_b, esp_a, esp_b, pfs_a=None, pfs_b=None, auth_a=None, auth_b=None, who=("site", "hub")):
    """First match in the order side a offers. `auth_x` is (own method, set accepted from the peer)."""
    r = Agreement()
    r.ike = next((m for a in ike_a for b in ike_b if (m := _ike_match(a, b))), None)
    if not r.ike:
        r.faults["ike"] = (f"IKE: {who[0]} offers {_offers(ike_a)}; {who[1]} accepts {_offers(ike_b)}")
    if auth_a and auth_b and not (auth_a[0] in auth_b[1] and auth_b[0] in auth_a[1]):
        r.faults["auth"] = (f"authentication: {who[0]} uses {auth_a[0]} and expects {'/'.join(sorted(auth_a[1]))}; "
                            f"{who[1]} uses {auth_b[0]} and expects {'/'.join(sorted(auth_b[1]))}")
    r.esp = next((a for a in esp_a for b in esp_b if (a.encr, a.integ, a.mode) == (b.encr, b.integ, b.mode)), None)
    if not r.esp:
        r.faults["esp"] = f"ESP: {who[0]} offers {_offers(esp_a)}; {who[1]} accepts {_offers(esp_b)}"
    if pfs_a != pfs_b:
        r.faults["pfs"] = (f"PFS: {who[0]} asks for {_pfs(pfs_a)}, {who[1]} for {_pfs(pfs_b)}. "
                           "The tunnel comes up and fails at its first child rekey")
    return r


def _offers(items):
    return " or ".join(i.label() for i in items) or "nothing"


def _pfs(group):
    return f"group {group}" if group else "none"


def esp_size(packet, esp, nat=False, gre=False):
    """IPv4 length on the wire of an IPv4 packet of this length after ESP."""
    if gre:
        packet += 24 if esp.mode == "tunnel" else 4
    aead = esp.encr in AEAD
    block = 4 if aead else BLOCK.get(esp.encr, 16)
    iv = 8 if aead else IV.get(esp.encr, 16)
    icv = 16 if aead else ICV[esp.integ]
    padded = -(-(packet + 2) // block) * block
    return 20 + (8 if nat else 0) + 8 + iv + padded + icv


def esp_capacity(link, esp, nat=False, gre=False):
    """Largest IPv4 packet that still fits the link after ESP."""
    size = link
    while size > 0 and esp_size(size, esp, nat, gre) > link:
        size -= 1
    return size
