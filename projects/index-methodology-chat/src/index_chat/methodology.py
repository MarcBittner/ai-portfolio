"""The methodology is plain data; code alone decides who is in the index and at what weight."""

import hashlib
import json
from dataclasses import asdict, dataclass, field, replace

from index_chat.data import BY_SYM, THEMES, UNIVERSE, mcap_at, trailing_return

WEIGHTINGS = ("equal", "market_cap", "momentum")
REBALANCES = {"monthly": 1, "quarterly": 3, "annual": 12}
LIMITS = {"cap_pct": (5.0, 50.0), "max_names": (3, 20), "min_mcap_b": (0.0, 200.0)}
MIN_NAMES = 3


@dataclass(frozen=True)
class Methodology:
    themes: tuple[str, ...] = ()
    exclude_themes: tuple[str, ...] = ()
    exclude_syms: tuple[str, ...] = ()
    min_mcap_b: float = 0.0
    max_names: int = 10
    weighting: str = "equal"
    cap_pct: float = 25.0
    rebalance: str = "quarterly"

    def to_dict(self) -> dict:
        d = asdict(self)
        return {k: list(v) if isinstance(v, tuple) else v for k, v in d.items()}

    def fingerprint(self) -> str:
        raw = json.dumps(self.to_dict(), sort_keys=True)
        return hashlib.sha256(raw.encode()).hexdigest()[:12]


@dataclass
class Holding:
    sym: str
    weight: float
    why: list[str] = field(default_factory=list)


def clamp(m: Methodology) -> tuple[Methodology, list[str]]:
    notes: list[str] = []
    changes: dict = {}
    for key, (lo, hi) in LIMITS.items():
        v = getattr(m, key)
        if v < lo or v > hi:
            nv = type(v)(min(hi, max(lo, v)))
            notes.append(f"{key} {v} is outside {lo}-{hi}; set to {nv}")
            changes[key] = nv
    if m.weighting not in WEIGHTINGS:
        notes.append(f"weighting '{m.weighting}' is unknown; kept equal")
        changes["weighting"] = "equal"
    if m.rebalance not in REBALANCES:
        notes.append(f"rebalance '{m.rebalance}' is unknown; kept quarterly")
        changes["rebalance"] = "quarterly"
    changes["themes"] = tuple(t for t in m.themes if t in THEMES and t not in m.exclude_themes)
    changes["exclude_themes"] = tuple(t for t in m.exclude_themes if t in THEMES)
    changes["exclude_syms"] = tuple(s for s in m.exclude_syms if s in BY_SYM)
    return replace(m, **changes), notes


def select(m: Methodology, month: int) -> list[Holding]:
    """Constituents at one rebalance month, using only data known at that month."""
    eligible = []
    for c in UNIVERSE:
        if m.themes and c.theme not in m.themes:
            continue
        if c.theme in m.exclude_themes or c.sym in m.exclude_syms:
            continue
        cap = mcap_at(c.sym, month)
        if cap < m.min_mcap_b:
            continue
        eligible.append((c, cap))
    eligible.sort(key=lambda x: (-x[1], x[0].sym))
    chosen = eligible[: m.max_names]
    if not chosen:
        return []

    if m.weighting == "market_cap":
        raw = {c.sym: cap for c, cap in chosen}
    elif m.weighting == "momentum":
        raw = {}
        for c, _ in chosen:
            r = trailing_return(c.sym, month)
            raw[c.sym] = max(0.05, 1.0 + (r if r is not None else 0.0))
    else:
        raw = {c.sym: 1.0 for c, _ in chosen}
    weights = cap_weights(raw, m.cap_pct / 100.0)

    out = []
    for rank, (c, cap) in enumerate(chosen, 1):
        why = [f"theme {c.theme}" + (" is in the thesis" if m.themes else " (no theme filter)")]
        if m.min_mcap_b:
            why.append(f"size ${cap:.1f}B is at least ${m.min_mcap_b:g}B")
        why.append(f"rank {rank} by size of {len(eligible)} eligible")
        out.append(Holding(c.sym, weights[c.sym], why))
    return out


def cap_weights(raw: dict[str, float], cap: float) -> dict[str, float]:
    """Proportional weights with a per-name cap; the excess goes to uncapped names.
    If every name hits the cap, the remainder is held as cash (weights sum below 1)."""
    w: dict[str, float] = {}
    open_ = dict(raw)
    left = 1.0
    while open_:
        total = sum(open_.values())
        over = [s for s, v in open_.items() if left * v / total > cap + 1e-12]
        if not over:
            for s, v in open_.items():
                w[s] = left * v / total
            break
        for s in over:
            w[s] = cap
            left -= cap
            del open_[s]
    return {s: round(w[s], 6) for s in raw}


def diff(old: Methodology | None, new: Methodology) -> list[str]:
    if old is None:
        return ["first version"]
    out = []
    a, b = old.to_dict(), new.to_dict()
    for k in b:
        if a[k] == b[k]:
            continue
        if isinstance(b[k], list):
            added = [x for x in b[k] if x not in a[k]]
            removed = [x for x in a[k] if x not in b[k]]
            parts = ([f"+{', '.join(added)}"] if added else []) + (
                [f"-{', '.join(removed)}"] if removed else [])
            out.append(f"{k}: {' '.join(parts)}")
        else:
            out.append(f"{k}: {a[k]} -> {b[k]}")
    return out or ["no rule changed"]


def rulebook(m: Methodology) -> list[str]:
    themes = ", ".join(m.themes) if m.themes else "all themes"
    lines = [f"1. Universe: companies in {themes}."]
    excl = list(m.exclude_themes) + list(m.exclude_syms)
    lines.append(f"2. Exclusions: {', '.join(excl) if excl else 'none'}.")
    lines.append(
        f"3. Size screen: market cap at the rebalance date of at least ${m.min_mcap_b:g}B."
        if m.min_mcap_b else "3. Size screen: none.")
    lines.append(f"4. Selection: the {m.max_names} largest eligible companies.")
    how = {"equal": "equal weight", "market_cap": "weight by market cap",
           "momentum": "weight by 1 + trailing 12-month return"}[m.weighting]
    lines.append(f"5. Weighting: {how}, no company above {m.cap_pct:g}%.")
    lines.append(f"6. Rebalance: {m.rebalance}, using only data known on that date.")
    return lines
