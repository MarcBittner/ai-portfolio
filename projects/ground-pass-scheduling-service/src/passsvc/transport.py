"""Downlink delivery: numbered segments, loss, retransmission of the gaps, and a checksum before release."""
import hashlib

SEGMENTS = 200
LOSS_EVERY = 23


def _payload(i: int) -> bytes:
    return hashlib.sha256(f"segment-{i}".encode()).digest()


def ranges(ids: list[int]) -> list[str]:
    out: list[list[int]] = []
    for i in ids:
        if out and i == out[-1][1] + 1:
            out[-1][1] = i
        else:
            out.append([i, i])
    return [str(a) if a == b else f"{a}-{b}" for a, b in out]


def run(contacts: list[dict], volume_gb: float) -> dict:
    manifest = hashlib.sha256(b"".join(_payload(i) for i in range(SEGMENTS))).hexdigest()
    per_gb = SEGMENTS / volume_gb
    received: dict[int, bytes] = {}
    sent_before: set[int] = set()
    log = []
    for k, c in enumerate(contacts):
        room = int(c["planned_gb"] * per_gb + 1e-6)
        if k == len(contacts) - 1:
            room += 1  # rounding across contacts must not strand the last segment
        batch = [i for i in range(SEGMENTS) if i not in received][:room]
        lost = []
        for i in batch:
            if i not in sent_before and i % LOSS_EVERY == 7:
                lost.append(i)
            else:
                received[i] = _payload(i)
        resent = [i for i in batch if i in sent_before]
        sent_before.update(batch)
        # the spare margin of the same contact repairs what it can
        spare = max(room - len(batch), 0)
        repaired = lost[:spare]
        for i in repaired:
            received[i] = _payload(i)
        log.append({"pass": c["id"], "antenna": c["antenna"], "sent": len(batch), "lost": len(lost),
                    "retransmitted": len(resent) + len(repaired), "missing_after": ranges([i for i in sorted(sent_before) if i not in received])})
    missing = [i for i in range(SEGMENTS) if i not in received]
    digest = hashlib.sha256(b"".join(received[i] for i in sorted(received))).hexdigest()
    complete = not missing and digest == manifest
    return {"segments": SEGMENTS, "received": len(received), "contacts": log, "missing": ranges(missing),
            "checksum_ok": complete, "status": "delivered" if complete else "held: incomplete, not released to the mission"}
