"""Which columns were added, removed or renamed.

A rename is reported as a fact only when the values prove it: the new column holds, in the rows the
earlier file had, exactly the values of the old one in the same order, the values are not all the
same, and no other column could be meant.
"""

import hashlib


class Part:
    def __init__(self, header, mark=None, **_):
        self.mark = mark
        self.hashes = [hashlib.blake2b(digest_size=16) for _ in header]
        self.first = None
        self.varies = [False] * len(header)
        self.at_mark = None

    def row(self, n, cells):
        if self.first is None:
            self.first = cells
        for i, value in enumerate(cells):
            data = value.encode()
            self.hashes[i].update(len(data).to_bytes(4, "big"))
            self.hashes[i].update(data)
            if value != self.first[i]:
                self.varies[i] = True
        if n == self.mark:
            self.at_mark = [h.hexdigest() for h in self.hashes]

    def finish(self, result):
        for i, col in enumerate(result["columns"]):
            col["digest"] = self.hashes[i].hexdigest()
            col["varies"] = self.varies[i]
            if self.at_mark:
                col["mark_digest"] = self.at_mark[i]


def match(old, new):
    """Return the pairs of columns that are the same column, and what to say about the rest."""
    before = {c["name"]: c for c in old["columns"]}
    after = {c["name"]: c for c in new["columns"]}
    pairs = [(c, after[n]) for n, c in before.items() if n in after]
    gone = [c for c in old["columns"] if c["name"] not in after]
    came = [c for c in new["columns"] if c["name"] not in before]
    found = []

    def same_values(a, b):
        return a.get("varies") and b.get("mark_digest") == a["digest"]

    for a in list(gone):
        hits = [b for b in came if same_values(a, b)]
        if len(hits) == 1 and sum(same_values(x, hits[0]) for x in gone) == 1:
            b = hits[0]
            gone.remove(a)
            came.remove(b)
            pairs.append((a, b))
            found.append(
                f'Column "{a["name"]}" was renamed to "{b["name"]}": all {old["rows"]:,} earlier rows '
                "hold the same values in the same order."
            )

    old_at = {c["name"]: i for i, c in enumerate(old["columns"])}
    new_at = {c["name"]: i for i, c in enumerate(new["columns"])}
    for a in list(gone):
        if not came:
            break
        only = len(gone) == 1 and len(came) == 1
        b = next((b for b in came if new_at[b["name"]] == old_at[a["name"]]), came[0] if only else None)
        if b:
            gone.remove(a)
            came.remove(b)
            found.append(
                f'Either "{a["name"]}" was renamed to "{b["name"]}", or "{a["name"]}" was removed and '
                f'"{b["name"]}" is new. The values do not show which.'
            )
    found += [f'Column "{c["name"]}" was removed.' for c in gone]
    found += [f'Column "{c["name"]}" is new.' for c in came]
    return pairs, found
