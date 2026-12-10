"""A small made-up sample graph with lab-level permissions and a hash-chained audit log."""

import hashlib
import json

# id: (lab, kind, label, derived from)
NODES = {
    "S-100": ("alpha", "sample", "patient-derived cell line, passage 4", []),
    "A-101": ("alpha", "aliquot", "aliquot 1, 50 uL", ["S-100"]),
    "A-102": ("alpha", "aliquot", "aliquot 2, 50 uL", ["S-100"]),
    "P-110": ("alpha", "plate", "96-well dose plate, well B3", ["A-101"]),
    "R-120": ("alpha", "result", "plate-reader IC50 = 42 nM, QC passed", ["P-110"]),
    "L-130": ("alpha", "library", "sequencing library, index 7", ["A-102"]),
    "R-140": ("alpha", "result", "sequencer coverage 31x, QC failed: below 50x", ["L-130"]),
    "S-200": ("beta", "sample", "compound screen stock, lot 9", []),
    "R-210": ("beta", "result", "HPLC purity 98.2 percent, QC passed", ["S-200"]),
}
USERS = {"alpha scientist": ["alpha"], "beta scientist": ["beta"], "platform auditor":
         ["alpha", "beta"]}


def trace(sample: str, user: str) -> list[dict]:
    """Everything derived from or leading to `sample` that this user may read."""
    labs = USERS.get(user, [])
    if sample not in NODES or NODES[sample][0] not in labs:
        return []
    keep, frontier = {sample}, [sample]
    while frontier:
        node = frontier.pop()
        parents = NODES[node][3]
        children = [k for k, v in NODES.items() if node in v[3]]
        # Walk up from the start, and down from anything found.
        for nxt in children + (parents if node == sample else []):
            if nxt not in keep and NODES[nxt][0] in labs:
                keep.add(nxt)
                frontier.append(nxt)
    return [{"id": k, "lab": v[0], "kind": v[1], "label": v[2], "from": v[3]}
            for k, v in NODES.items() if k in keep]


def digest(prev: str, entry: dict) -> str:
    return hashlib.sha256((prev + json.dumps(entry, sort_keys=True)).encode()).hexdigest()


class Audit:
    def __init__(self, limit: int = 200):
        self.limit = limit
        self.rows: list[dict] = []
        self.anchor = "genesis"

    def add(self, user: str, sample: str, returned: list[str]) -> dict:
        entry = {"user": user, "sample": sample, "returned": returned,
                 "allowed": bool(returned)}
        prev = self.rows[-1]["hash"] if self.rows else self.anchor
        row = {**entry, "hash": digest(prev, entry)}
        self.rows.append(row)
        while len(self.rows) > self.limit:
            self.anchor = self.rows.pop(0)["hash"]
        return row

    def verify(self, rows: list[dict] | None = None) -> bool:
        prev = self.anchor
        for row in self.rows if rows is None else rows:
            entry = {k: v for k, v in row.items() if k != "hash"}
            if digest(prev, entry) != row["hash"]:
                return False
            prev = row["hash"]
        return True
