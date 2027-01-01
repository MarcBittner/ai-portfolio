"""RFC 9162 section 2.1: checked against the recursive definition, then attacked."""
import hashlib

import pytest

from liveyes import record as r


def naive_root(entries):
    if not entries:
        return hashlib.sha256().digest()
    if len(entries) == 1:
        return hashlib.sha256(b"\x00" + entries[0]).digest()
    k = 1
    while k * 2 < len(entries):
        k *= 2
    return hashlib.sha256(b"\x01" + naive_root(entries[:k]) + naive_root(entries[k:])).digest()


ENTRIES = [f"line {i}".encode() for i in range(33)]


def test_root_matches_the_definition():
    for n in range(34):
        assert r.root(ENTRIES[:n]) == naive_root(ENTRIES[:n])


def test_every_inclusion_and_consistency_proof_verifies():
    for n in range(1, 34):
        head = r.root(ENTRIES[:n])
        for i in range(n):
            assert r.verify_inclusion(ENTRIES[i], i, n, r.inclusion_proof(i, ENTRIES[:n]), head)
        for m in range(1, n + 1):
            assert r.verify_consistency(m, n, r.root(ENTRIES[:m]), head, r.consistency_proof(m, ENTRIES[:n]))


@pytest.mark.parametrize("changed", range(9))
def test_every_edit_shows(changed):
    entries = ENTRIES[:9]
    head, old = r.root(entries), r.root(entries[:5])
    copy = list(entries)
    copy[changed] = b"edited"
    assert not r.verify_inclusion(copy[changed], changed, 9, r.inclusion_proof(changed, copy), head)
    proof_holds = r.verify_consistency(5, 9, old, head, r.consistency_proof(5, copy))
    assert not proof_holds
    # Against the copy's own head, the older head still tells the two apart when an old line changed.
    assert r.verify_consistency(5, 9, old, r.root(copy), r.consistency_proof(5, copy)) is (changed >= 5)
