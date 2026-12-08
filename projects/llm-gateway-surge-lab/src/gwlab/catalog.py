"""Fictional vendor catalog: 6 vendors, 50 models, three quality tiers."""

from dataclasses import dataclass

TIERS = ("fast", "standard", "deep")

# name: (price factor, latency factor, share of capacity)
VENDORS = {
    "aster": (1.00, 1.00, 0.28),
    "birch": (0.85, 1.20, 0.22),
    "cedar": (1.15, 0.80, 0.18),
    "dune": (0.70, 1.55, 0.14),
    "elm": (1.30, 0.70, 0.10),
    "fjord": (0.95, 1.10, 0.08),
}
MODELS_PER_VENDOR = {"aster": 10, "birch": 9, "cedar": 9, "dune": 8, "elm": 7, "fjord": 7}

# tier: ($ per 1M tokens, base latency ms, fleet capacity in M tokens per minute)
TIER_BASE = {"fast": (0.40, 450, 260.0), "standard": (2.50, 1400, 150.0),
             "deep": (9.00, 5200, 75.0)}


@dataclass(frozen=True)
class Model:
    id: str
    vendor: str
    tier: str
    price: float
    latency_ms: float
    tpm_m: float


def build() -> list[Model]:
    out: list[Model] = []
    for vendor, (price_f, lat_f, share) in VENDORS.items():
        n = MODELS_PER_VENDOR[vendor]
        tiers = [TIERS[i % 3] for i in range(n)]
        for i, tier in enumerate(tiers):
            price, lat, cap = TIER_BASE[tier]
            same = tiers.count(tier)
            spread = 1 + 0.04 * (i // 3)
            out.append(Model(f"{vendor}-{tier}-{i // 3 + 1}", vendor, tier,
                             round(price * price_f * spread, 3), round(lat * lat_f * spread, 1),
                             cap * share / same))
    return out


MODELS = build()
