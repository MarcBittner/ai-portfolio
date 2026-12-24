"""AMD SEV-SNP attestation report: the 1,184-byte layout from the SEV-SNP firmware ABI, version 2."""
import hashlib
import struct

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature, encode_dss_signature

SIZE, SIGNED = 0x4A0, 0x2A0
DEBUG_BIT = 1 << 19
TCB_BYTES = {"bootloader": 0, "tee": 1, "snp": 6, "microcode": 7}


def report_data(nonce: str, public_key: str) -> bytes:
    return hashlib.sha512(bytes.fromhex(nonce) + bytes.fromhex(public_key)).digest()


def build_report(chip_key, *, measurement: bytes, tcb: dict, nonce: str, public_key: str,
                 debug: bool = False, vmpl: int = 0) -> bytes:
    raw = bytearray(SIZE)
    struct.pack_into("<II", raw, 0x000, 2, 1)
    struct.pack_into("<Q", raw, 0x008, 0x30000 | (DEBUG_BIT if debug else 0))
    struct.pack_into("<II", raw, 0x030, vmpl, 1)
    level = bytearray(8)
    for name, at in TCB_BYTES.items():
        level[at] = tcb[name]
    for at in (0x038, 0x180, 0x1E0, 0x1F0):  # current, reported, committed, launch
        raw[at:at + 8] = level
    raw[0x050:0x090] = report_data(nonce, public_key)
    raw[0x090:0x0C0] = measurement
    raw[0x1A0:0x1E0] = hashlib.sha512(b"invented chip").digest()
    r, s = decode_dss_signature(chip_key.sign(bytes(raw[:SIGNED]), ec.ECDSA(hashes.SHA384())))
    raw[0x2A0:0x2E8] = r.to_bytes(72, "little")
    raw[0x2E8:0x330] = s.to_bytes(72, "little")
    return bytes(raw)


def read_report(raw: bytes) -> dict:
    if len(raw) != SIZE:
        raise ValueError(f"a report is {SIZE} bytes, this is {len(raw)}")
    version, _ = struct.unpack_from("<II", raw, 0)
    if version not in (2, 3):
        raise ValueError(f"report version {version} is not supported")
    vmpl, algorithm = struct.unpack_from("<II", raw, 0x030)
    if algorithm != 1:
        raise ValueError("signature algorithm is not ECDSA P-384 with SHA-384")
    return {"debug": bool(struct.unpack_from("<Q", raw, 0x008)[0] & DEBUG_BIT), "vmpl": vmpl,
            "report_data": raw[0x050:0x090], "measurement": raw[0x090:0x0C0].hex(),
            "tcb": {name: raw[0x180 + at] for name, at in TCB_BYTES.items()}}


def signature_ok(raw: bytes, public_key) -> bool:
    r, s = (int.from_bytes(raw[a:a + 72], "little") for a in (0x2A0, 0x2E8))
    try:
        public_key.verify(encode_dss_signature(r, s), raw[:SIGNED], ec.ECDSA(hashes.SHA384()))
        return True
    except (InvalidSignature, ValueError):
        return False
