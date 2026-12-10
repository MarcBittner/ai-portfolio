"""Coverage-guided fuzzing, crash de-duplication, minimization and cross-boundary chaining."""

from __future__ import annotations

import random
from dataclasses import dataclass, replace

from tcfuzz import target as t

FIELDS = ("flags", "seq", "length", "opcode", "args", "signature", "sequence-of-frames")
BUDGET = 6000
SEED = 7


@dataclass(frozen=True)
class Frame:
    flags: int = 0
    seq: int = 1
    body: bytes = bytes([t.NOOP])
    signed: bool = True
    length: int | None = None

    def raw(self) -> bytes:
        return t.encode(self.flags, self.seq, self.body, self.signed, length=self.length)


SEEDS: tuple[tuple[Frame, ...], ...] = (
    (Frame(),),
    (Frame(body=bytes([t.SET_MODE, 1])),),
    (Frame(body=bytes([t.LOAD_TABLE, 0, 4, 1, 2, 3, 4])),),
    (Frame(flags=t.SEGMENTED, body=bytes([0]) + bytes(20)),
     Frame(flags=t.SEGMENTED, seq=2, body=bytes([1]) + bytes(20))),
    (Frame(body=bytes([t.ARM])), Frame(seq=2, body=bytes([t.FIRE, 5]))),
)

EDGE = (0, 1, 3, 4, 31, 32, 33, 63, 64, 127, 128, 255)


def _mutate_frame(f: Frame, what: str, rng: random.Random) -> Frame:
    if what == "flags":
        return replace(f, flags=f.flags ^ (1 << rng.randrange(3)))
    if what == "seq":
        return replace(f, seq=rng.choice([0, 1, 2, max(f.seq - 1, 0), f.seq + 1, 0xFFFF]))
    if what == "length":
        return replace(f, length=rng.choice([len(f.body) + 1, len(f.body) + 64, 0xFFFF, 0, None]))
    if what == "signature":
        return replace(f, signed=not f.signed)
    body = bytearray(f.body or b"\x00")
    if what == "opcode":
        body[0] = rng.choice([*t.OPCODES, rng.randrange(256)])
    else:
        move = rng.randrange(4)
        if move == 0 and len(body) > 1:
            body[rng.randrange(1, len(body))] = rng.choice(EDGE)
        elif move == 1:
            body += bytes([rng.choice(EDGE)]) * rng.choice([1, 2, 16, 40])
        elif move == 2 and len(body) > 1:
            del body[rng.randrange(1, len(body)):]
        else:
            body.append(rng.choice(EDGE))
        # keep the table count consistent so mutations reach the bounds check behind it
        if body[0] == t.LOAD_TABLE and len(body) >= 3 and rng.random() < 0.7:
            body[2] = (len(body) - 3) & 0xFF
    return replace(f, body=bytes(body[:200]))


def _mutate(case: tuple[Frame, ...], rng: random.Random, focus: tuple[str, ...]) -> tuple[Frame, ...]:
    frames = list(case)
    for _ in range(rng.choice([1, 1, 2, 3])):
        what = rng.choice(focus) if focus and rng.random() < 0.7 else rng.choice(FIELDS)
        i = rng.randrange(len(frames))
        if what == "sequence-of-frames":
            if len(frames) < 4 and rng.random() < 0.6:
                extra = frames[i] if rng.random() < 0.5 else replace(frames[i], seq=frames[i].seq + 1)
                frames.insert(rng.randrange(len(frames) + 1), extra)
            elif len(frames) > 1:
                del frames[i]
        else:
            frames[i] = _mutate_frame(frames[i], what, rng)
    return tuple(frames)


def _run(release: str, case: tuple[Frame, ...]) -> dict:
    return t.replay(release, [f.raw() for f in case])


def minimize(release: str, case: tuple[Frame, ...], defect: str) -> tuple[Frame, ...]:
    def keeps(c):
        return bool(c) and _run(release, c)["fault"] == defect

    changed = True
    while changed:
        changed = False
        for i in range(len(case)):
            c = case[:i] + case[i + 1:]
            if keeps(c):
                case, changed = c, True
                break
        if changed:
            continue
        for i, f in enumerate(case):
            options = []
            if f.flags:
                options += [replace(f, flags=f.flags & ~bit) for bit in (1, 2, 4) if f.flags & bit]
            if f.length is not None and f.length > len(f.body) + 1:
                options.append(replace(f, length=len(f.body) + 1))
            if len(f.body) > 1:
                options += [replace(f, body=f.body[:len(f.body) // 2]), replace(f, body=f.body[:-1])]
                if f.body[0] == t.LOAD_TABLE and len(f.body) > 3:
                    options.append(replace(f, body=f.body[:-1][:2] + bytes([len(f.body) - 4]) + f.body[3:-1]))
            if f.seq > 1:
                options.append(replace(f, seq=1))
            for o in options:
                c = case[:i] + (o,) + case[i + 1:]
                if keeps(c):
                    case, changed = c, True
                    break
            if changed:
                break
    return case


def access_needed(release: str, case: tuple[Frame, ...], defect: str) -> str:
    """'radio' if the crash reproduces with no valid signature, else 'ground' (needs the signing key)."""
    unsigned = tuple(replace(f, signed=False) for f in case)
    # the parser checks length before authentication, so unsigned frames still reach that defect
    return "radio" if _run(release, unsigned)["fault"] == defect else "ground"


def finding(release: str, case: tuple[Frame, ...], defect: str, iteration: int) -> dict:
    small = minimize(release, case, defect)
    title, severity, tactic, fix = t.DEFECTS[defect]
    hexes = [f.raw().hex() for f in small]
    return {
        "defect": defect, "title": title, "severity": severity, "tactic": tactic, "fix": fix,
        "detail": _run(release, small)["detail"], "found_at": iteration,
        "access": access_needed(release, small, defect),
        "frames": hexes,
        "bytes_before": sum(len(f.raw()) for f in case), "bytes_after": sum(len(f.raw()) for f in small),
        "replay": f"python -m tcfuzz.replay {release} " + " ".join(hexes),
        "_case": small,
    }


def campaign(release: str, budget: int = BUDGET, seed: int = SEED, focus: tuple[str, ...] = ()) -> dict:
    rng = random.Random(seed)
    corpus = list(SEEDS)
    covered: set = set()
    for c in corpus:
        covered |= _run(release, c)["coverage"]
    found: dict[str, dict] = {}
    for i in range(1, budget + 1):
        case = _mutate(rng.choice(corpus), rng, focus)
        out = _run(release, case)
        if out["fault"]:
            if out["fault"] not in found:
                found[out["fault"]] = finding(release, case, out["fault"], i)
        elif out["coverage"] - covered:
            covered |= out["coverage"]
            corpus.append(case)
    order = {"critical": 0, "high": 1, "medium": 2}
    return {
        "release": release, "budget": budget, "seed": seed, "corpus": len(corpus), "branches": len(covered),
        "findings": sorted(found.values(), key=lambda f: (order[f["severity"]], f["found_at"])),
    }


def random_bytes_campaign(release: str, budget: int = BUDGET, seed: int = SEED) -> dict:
    """Baseline: flip bytes of valid frames without understanding the format."""
    rng = random.Random(seed)
    found: set = set()
    rejected_at_checksum = 0
    for _ in range(budget):
        frames = [bytearray(f.raw()) for f in rng.choice(SEEDS)]
        victim = rng.choice(frames)
        for _ in range(rng.randrange(1, 4)):
            victim[rng.randrange(len(victim))] = rng.randrange(256)
        if t.crc16(bytes(victim[:-2])) != int.from_bytes(victim[-2:], "big"):
            rejected_at_checksum += 1
        out = t.replay(release, [bytes(f) for f in frames])
        if out["fault"]:
            found.add(out["fault"])
    return {"release": release, "budget": budget, "defects_found": sorted(found),
            "rejected_at_checksum": rejected_at_checksum}


def chains(release: str, findings: list[dict]) -> list[dict]:
    """Try to reach each ground-only defect from the radio by stacking it on the auth bypass, and run the result."""
    if not any(f["defect"] == "auth-bypass" for f in findings):
        return []
    effects = {"table-overflow": "Flight software tables overwritten from the radio",
               "reassembly-overflow": "Flight software memory overwritten from the radio",
               "replay": "An old command runs again, sent from the radio",
               "mode-index": "Flight software reads outside the attitude mode table"}
    out = []
    for f in findings:
        if f["defect"] == "auth-bypass" or f["access"] != "ground":
            continue
        stacked = [replace(x, signed=False, flags=x.flags | t.MAINTENANCE).raw() for x in f["_case"]]
        # let the bypass pass silently so the run shows what lies behind it
        if t.replay(release, stacked, halt_on_bypass=False)["fault"] != f["defect"]:
            continue
        out.append({"defect": f["defect"], "frames": [x.hex() for x in stacked],
                    "steps": ["Radio transmitter in view, no signing key",
                              "Maintenance flag set: authentication skipped", f["title"],
                              effects.get(f["defect"], "Flight software fault")]})
    return out
