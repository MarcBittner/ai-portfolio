"""The hash tree of RFC 9162 section 2.1 (https://www.rfc-editor.org/rfc/rfc9162.html), with both proofs."""
import hashlib


def _sha(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def leaf_hash(entry: bytes) -> bytes:
    return _sha(b"\x00" + entry)


def _node(left: bytes, right: bytes) -> bytes:
    return _sha(b"\x01" + left + right)


def _split(n: int) -> int:
    """The largest power of two smaller than n."""
    return 1 << ((n - 1).bit_length() - 1)


def root(entries: list[bytes]) -> bytes:
    if not entries:
        return _sha(b"")
    if len(entries) == 1:
        return leaf_hash(entries[0])
    k = _split(len(entries))
    return _node(root(entries[:k]), root(entries[k:]))


def inclusion_proof(m: int, entries: list[bytes]) -> list[bytes]:
    if len(entries) <= 1:
        return []
    k = _split(len(entries))
    if m < k:
        return inclusion_proof(m, entries[:k]) + [root(entries[k:])]
    return inclusion_proof(m - k, entries[k:]) + [root(entries[:k])]


def verify_inclusion(entry: bytes, index: int, size: int, path: list[bytes], head: bytes) -> bool:
    """Section 2.1.3.2."""
    if index >= size:
        return False
    fn, sn, r = index, size - 1, leaf_hash(entry)
    for p in path:
        if sn == 0:
            return False
        if fn & 1 or fn == sn:
            r = _node(p, r)
            while not fn & 1 and fn:
                fn, sn = fn >> 1, sn >> 1
        else:
            r = _node(r, p)
        fn, sn = fn >> 1, sn >> 1
    return sn == 0 and r == head


def consistency_proof(first: int, entries: list[bytes]) -> list[bytes]:
    """Section 2.1.4.1."""
    def sub(m, part, whole):
        if m == len(part):
            return [] if whole else [root(part)]
        k = _split(len(part))
        if m <= k:
            return sub(m, part[:k], whole) + [root(part[k:])]
        return sub(m - k, part[k:], False) + [root(part[:k])]

    return sub(first, entries, True)


def verify_consistency(first: int, second: int, first_head: bytes, second_head: bytes, proof: list[bytes]) -> bool:
    """Section 2.1.4.2. Equal sizes need no proof, only equal heads."""
    if first == second:
        return not proof and first_head == second_head
    if not proof or not 0 < first < second:
        return False
    path = list(proof)
    if first & (first - 1) == 0:
        path.insert(0, first_head)
    fn, sn = first - 1, second - 1
    while fn & 1:
        fn, sn = fn >> 1, sn >> 1
    fr = sr = path[0]
    for c in path[1:]:
        if sn == 0:
            return False
        if fn & 1 or fn == sn:
            fr, sr = _node(c, fr), _node(c, sr)
            while not fn & 1 and fn:
                fn, sn = fn >> 1, sn >> 1
        else:
            sr = _node(sr, c)
        fn, sn = fn >> 1, sn >> 1
    return sn == 0 and fr == first_head and sr == second_head
