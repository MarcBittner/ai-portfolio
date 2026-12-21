from __future__ import annotations

import hashlib
import json


class Audit:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, kind: str, detail: str) -> None:
        prev = self.rows[-1]["hash"] if self.rows else "0" * 16
        body = {"n": len(self.rows) + 1, "kind": kind, "detail": detail, "prev": prev}
        body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
        self.rows.append(body)

    def valid(self) -> bool:
        prev = "0" * 16
        for r in self.rows:
            b = {k: r[k] for k in ("n", "kind", "detail", "prev")}
            if r["prev"] != prev or hashlib.sha256(json.dumps(b, sort_keys=True).encode()).hexdigest()[:16] != r["hash"]:
                return False
            prev = r["hash"]
        return True
