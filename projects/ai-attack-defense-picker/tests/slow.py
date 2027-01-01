"""A second count of the expected loss of one mix, written on its own: plain loops, no shared code but the draws."""

FLOOR = 0.05


def expected_loss(engine, data, chosen: set[str]) -> float:
    total = 0.0
    for threat in data["threats"]:
        effects = []
        for row in data["today"]:
            effects += [(row["id"], e) for e in row["effects"] if e["threat"] == threat["id"]]
        for row in data["items"]:
            if row["id"] in chosen:
                effects += [(row["id"], e) for e in row["effects"] if e["threat"] == threat["id"]]
        often, size = engine.often(threat["id"]), engine.size(threat["id"])
        best: dict[tuple, tuple] = {}
        for owner, effect in effects:
            side = "stops" if "stops" in effect else "smaller"
            key = (side, effect["step"] if side == "stops" else None, effect["kind"])
            shares = engine.share(owner, effect)
            mean = sum(shares) / len(shares)
            if key not in best or mean > best[key][0]:
                best[key] = (mean, shares)
        for d in range(data["draws"]):
            through, part = 1.0, 1.0
            for (side, _, _), (_, shares) in best.items():
                if side == "stops":
                    through *= 1 - shares[d]
                else:
                    part *= 1 - shares[d]
            if threat["never_zero"]:
                through = max(through, FLOOR)
            total += often[d] * size[d] * through * part
    return total / data["draws"]
