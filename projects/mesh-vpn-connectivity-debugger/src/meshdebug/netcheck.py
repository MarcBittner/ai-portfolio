from __future__ import annotations

import re
from typing import Any


def parse(text: str) -> dict[str, Any]:
    """Parse a netcheck-style report. NAT kind follows MappingVariesByDestIP: endpoint-dependent mapping = hard."""
    def flag(key: str) -> bool | None:
        m = re.search(rf"{key}:\s*(true|false)", text, re.I)
        return None if not m else m.group(1).lower() == "true"

    ipv4 = re.search(r"IPv4:\s*yes,\s*([\d.]+:\d+)", text)
    latency = {c: float(ms) for c, ms in re.findall(r"-\s*([a-z0-9]+):\s*([\d.]+)ms", text)}
    udp, varies = flag("UDP"), flag("MappingVariesByDestIP")
    kind = "udp_blocked" if udp is False else "unknown" if varies is None else "hard" if varies else "easy"
    return {"udp": udp, "public_endpoint": ipv4.group(1) if ipv4 else None, "mapping_varies": varies,
            "hairpin": flag("HairPinning"), "latency_ms": latency,
            "nearest_derp": min(latency, key=latency.get) if latency else None, "nat": kind}
