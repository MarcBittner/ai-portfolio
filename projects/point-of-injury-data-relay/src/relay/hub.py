"""Hub ingest: verify signature, drop duplicates, quarantine conflicts, report gaps and chain breaks."""
from __future__ import annotations

import hmac
from dataclasses import dataclass, field

from .edge import GENESIS, device_key, rec_hash, sign


@dataclass
class Hub:
    received: dict[str, dict[int, dict]] = field(default_factory=dict)
    arrival: dict[str, dict[int, int]] = field(default_factory=dict)
    quarantine: dict[str, list[dict]] = field(default_factory=dict)
    duplicates: dict[str, int] = field(default_factory=dict)
    bad_sig: dict[str, set[int]] = field(default_factory=dict)

    def ingest(self, arrive_ts: int, records: list[dict]) -> None:
        for rec in records:
            dev, seq = rec["device"], rec["seq"]
            store = self.received.setdefault(dev, {})
            q = self.quarantine.setdefault(dev, [])
            digest = rec_hash(rec)
            if not hmac.compare_digest(rec["sig"], sign(device_key(dev), digest)):
                q.append({"seq": seq, "reason": "signature does not match payload"})
                self.bad_sig.setdefault(dev, set()).add(seq)
                store.setdefault(seq, rec)
                continue
            old = store.get(seq)
            if old is None:
                store[seq] = rec
                self.arrival.setdefault(dev, {})[seq] = arrive_ts
            elif seq in self.bad_sig.get(dev, ()):
                store[seq] = rec
                self.bad_sig[dev].discard(seq)
                self.arrival.setdefault(dev, {})[seq] = arrive_ts
            elif rec_hash(old) == digest:
                self.duplicates[dev] = self.duplicates.get(dev, 0) + 1
            else:
                q.append({"seq": seq, "reason": "conflicting record for an already accepted sequence number"})

    def accepted(self, dev: str) -> list[dict]:
        bad = self.bad_sig.get(dev, set())
        return [r for s, r in sorted(self.received.get(dev, {}).items()) if s not in bad]

    def report(self, dev: str, expected: int | None = None) -> dict:
        store = self.received.get(dev, {})
        seqs = sorted(store)
        top = (expected - 1) if expected is not None else (seqs[-1] if seqs else -1)
        gaps = []
        run_start = None
        for s in range(top + 1):
            if s not in store:
                run_start = s if run_start is None else run_start
            elif run_start is not None:
                gaps.append([run_start, s - 1])
                run_start = None
        if run_start is not None:
            gaps.append([run_start, top])
        breaks = []
        for s in seqs:
            prev_rec = store.get(s - 1)
            expect = GENESIS if s == 0 else (rec_hash(prev_rec) if prev_rec else None)
            if expect is not None and store[s]["prev"] != expect:
                breaks.append(s - 1)
        bad = self.bad_sig.get(dev, set())
        return {
            "accepted": len(store) - len(bad),
            "duplicates_dropped": self.duplicates.get(dev, 0),
            "quarantined": list(self.quarantine.get(dev, [])),
            "gaps": gaps,
            "chain_breaks_after": sorted(set(breaks)),
            "verified": not bad and not gaps and not breaks,
        }
