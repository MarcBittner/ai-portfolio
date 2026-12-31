"""Matches the two captures packet by packet and names one cause, or says it cannot."""
from statistics import median

from .pcap import Packet

BIG = 1400


def _pct(part: int, whole: int) -> float:
    return round(100 * part / whole, 1) if whole else 0.0


def analyze(dc: list[Packet], office: list[Packet]) -> dict:
    if not dc or not office:
        raise ValueError("both captures need packets")
    server = max({p.src for p in dc}, key=lambda a: sum(p.size for p in dc if p.src == a))
    down = [p for p in dc if p.src == server]
    up = [p for p in office if p.src != server]
    at_office = {p.key: p for p in office}
    at_dc = {p.key: p for p in dc}
    lost_down = [p for p in down if p.key not in at_office]
    lost_up = [p for p in up if p.key not in at_dc]
    big = [p for p in down if p.size > BIG]
    big_lost = [p for p in lost_down if p.size > BIG]
    small_lost = len(lost_down) - len(big_lost)

    seen: set[tuple] = set()
    resent = 0
    for p in down:
        if (p.seq, p.size) in seen:
            resent += 1
        seen.add((p.seq, p.size))

    start = min(p.t for p in dc + office)
    transit = [(p.t - start, (at_office[p.key].t - p.t) * 1000) for p in down if p.key in at_office]
    base = sorted(ms for _, ms in transit)[len(transit) // 10] if transit else 0.0

    replies: dict[int, float] = {}
    for p in down:
        replies.setdefault(p.ack, p.t)
    server_ms = [(replies[p.seq + p.size] - p.t) * 1000 for p in dc if p.src != server and p.seq + p.size in replies]

    bins = []
    for n in range(int(max(p.t for p in dc) - start) // 5 + 1):
        inside = [ms for t, ms in transit if n * 5 <= t < n * 5 + 5]
        bins.append({
            "second": n * 5,
            "lost": sum(1 for p in lost_down if n * 5 <= p.t - start < n * 5 + 5),
            "transit_ms": round(median(inside), 1) if inside else None,
        })
    slow_bins = [b for b in bins if b["transit_ms"] is not None and b["transit_ms"] > max(4 * base, base + 50)]

    m = {
        "sent": len(down), "lost_down": len(lost_down), "lost_up": len(lost_up), "loss_pct": _pct(len(lost_down), len(down)),
        "big_sent": len(big), "big_lost": len(big_lost), "small_lost": small_lost, "resent": resent,
        "transit_ms": round(base, 1), "worst_transit_ms": max((b["transit_ms"] or 0 for b in bins), default=0),
        "server_ms": round(median(server_ms), 0) if server_ms else 0.0,
    }
    if big and len(big_lost) == len(big) and not small_lost:
        cause = "packet_size"
    elif lost_down and _pct(len(lost_down), len(down)) >= 0.5:
        cause = "path_loss"
    elif slow_bins:
        cause = "queue"
    elif m["server_ms"] > 500:
        cause = "server"
    elif not lost_down and not lost_up:
        cause = "healthy"
    else:
        cause = "unknown"
    examples = [{"second": round(p.t - start, 3), "ip_id": p.ident, "seq": p.seq, "bytes": p.size} for p in lost_down[:6]]
    return {"cause": cause, "measures": m, "timeline": bins, "examples": examples,
            "loss_seconds": [b["second"] for b in bins if b["lost"]], "slow_seconds": [b["second"] for b in slow_bins]}
