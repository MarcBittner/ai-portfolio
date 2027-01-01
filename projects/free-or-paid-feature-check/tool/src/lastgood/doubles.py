"""Rows that are exact copies of an earlier row.

A short fingerprint of each row goes to one of 64 temporary files, so only a 64th of the
fingerprints is ever in memory.
"""

import hashlib
import tempfile

from lastgood.read import plural

BUCKETS = 64


class Part:
    def __init__(self, header, **_):
        self.files = [tempfile.TemporaryFile() for _ in range(BUCKETS)]  # noqa: SIM115, closed in finish()

    def row(self, n, cells):
        key = hashlib.blake2b(digest_size=16)
        for value in cells:
            data = value.encode()
            key.update(len(data).to_bytes(4, "big"))
            key.update(data)
        digest = key.digest()
        self.files[digest[0] % BUCKETS].write(digest + n.to_bytes(8, "big"))

    def finish(self, result):
        count, first = 0, None
        for f in self.files:
            f.seek(0)
            seen = set()
            while record := f.read(24):
                digest = record[:16]
                if digest in seen:
                    count += 1
                    row = int.from_bytes(record[16:], "big")
                    first = row if first is None else min(first, row)
                else:
                    seen.add(digest)
            f.close()
        result["doubles"] = {"count": count, "first": first}


def compare(old, new):
    a = old.get("doubles", {}).get("count", 0)
    b = new["doubles"]["count"]
    if a == b:
        return []
    text = f"{plural(b, 'row is a copy', 'rows are copies')} of an earlier row, before {a:,}."
    if b:
        text += f" The first is data row {new['doubles']['first']}."
    return [(None, text)]
