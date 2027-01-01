"""Compare sales channels like with like (direct standardisation by insurer group)."""

from collections import defaultdict

PAPERWORK_DONE = 2  # index of the date that shows paperwork is complete
SIGNED_UP = 1


def channels(orders) -> list:
    """Share of signed-up orders with complete paperwork: as counted, and at one common insurer mix."""
    signed = [o for o in orders if o.dates[SIGNED_UP]]
    mix = defaultdict(int)
    cells = defaultdict(lambda: [0, 0])  # (channel, insurer) -> [signed up, paperwork done]
    for o in signed:
        mix[o.insurer] += 1
        cell = cells[o.channel, o.insurer]
        cell[0] += 1
        cell[1] += o.dates[PAPERWORK_DONE] is not None
    overall = {g: sum(cells[c, g][1] for c, h in list(cells) if h == g) / n for g, n in mix.items()}
    out = []
    for channel in dict.fromkeys(o.channel for o in signed):
        own = {g: cells.get((channel, g), (0, 0)) for g in mix}
        total = sum(n for n, _ in own.values())
        # A group the channel never brought is filled with that group's rate over all channels.
        same = sum((own[g][1] / own[g][0] if own[g][0] else overall[g]) * n for g, n in mix.items()) / len(signed)
        out.append({
            "channel": channel,
            "orders": total,
            "medicare_share": own.get("Medicare", (0, 0))[0] / total,
            "raw": sum(done for _, done in own.values()) / total,
            "same_mix": same,
        })
    return out


def gap(rows: list, channel: str, key: str) -> float:
    """The other channels' average minus this channel's figure; positive means it looks worse."""
    others = [r for r in rows if r["channel"] != channel]
    mine = next(r for r in rows if r["channel"] == channel)
    return sum(r[key] * r["orders"] for r in others) / sum(r["orders"] for r in others) - mine[key]
