"""Mock model providers. Latency, failures and output are deterministic functions of
(job, attempt) so a run reproduces to the digit; `chaos` lets a visitor break a provider."""

import asyncio
import hashlib
from dataclasses import dataclass, field


class Retryable(Exception):
    pass


class Fatal(Exception):
    pass


def h(*parts) -> int:
    return int(hashlib.sha256(":".join(map(str, parts)).encode()).hexdigest()[:12], 16)


@dataclass
class Spec:
    name: str
    kind: str
    base_ms: int
    spread_ms: int
    fail_pct: int
    timeout_ms: int
    max_parallel: int
    chaos: str = field(default="ok")

    def cost_cents(self, seconds: int) -> int:
        return 6 * seconds if self.kind == "motion" else {"lumen-image": 4}.get(self.name, 1)


PROVIDERS = {
    "lumen-image": Spec("lumen-image", "still", 700, 500, 8, 4000, 4),
    "sketch-image": Spec("sketch-image", "still", 300, 200, 0, 3000, 4),
    "kinetic-video": Spec("kinetic-video", "motion", 2200, 1600, 40, 6000, 2),
}
CHAINS = {"still": ["lumen-image", "sketch-image"], "motion": ["kinetic-video", "lumen-image"]}
CHAOS_MODES = ("ok", "down", "slow")


def latency_ms(spec: Spec, job_id: str, attempt: int) -> int:
    if spec.chaos == "down":
        return 150
    ms = spec.base_ms + h("lat", spec.name, job_id, attempt) % (spec.spread_ms + 1)
    return ms * 5 if spec.chaos == "slow" else ms


def fault(spec: Spec, job_id: str, attempt: int) -> str | None:
    if spec.chaos == "down":
        return "503 provider unavailable"
    if h("fail", spec.name, job_id, attempt) % 100 < spec.fail_pct:
        return "429 rate limited" if h("kind", job_id, attempt) % 2 else "500 upstream error"
    return None


PALETTES = [
    ("#0b132b", "#1c2541", "#f4a261"),
    ("#1b1b2f", "#162447", "#e43f5a"),
    ("#10002b", "#3c096c", "#ff9e00"),
    ("#0d1b2a", "#1b263b", "#90e0ef"),
    ("#1a1a1a", "#2d2d2d", "#ffd166"),
]


def render(shot: dict, provider: str, degraded: bool, seed: str) -> str:
    """A deterministic storyboard frame: palette, horizon and subject position come from the
    shot text hash; framing from the shot size; motion shots get a camera-path arrow."""
    n = h("art", seed, shot["description"])
    a, b, c = PALETTES[n % len(PALETTES)]
    horizon = 40 + n // 7 % 30
    size = {"wide": 14, "medium": 26, "close": 46, "insert": 34}.get(shot["size"], 26)
    x = 25 + n // 11 % 50
    motion = ""
    if shot["kind"] == "motion":
        motion = (
            f'<path d="M 12 92 Q 50 {70 - n % 10} 88 92" stroke="{c}" stroke-width="1.2" '
            f'fill="none" stroke-dasharray="3 2"/><circle cx="88" cy="92" r="1.6" fill="{c}"/>'
        )
    tag = f"{provider}{' · degraded' if degraded else ''}"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" preserveAspectRatio="xMidYMid slice">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{a}"/>'
        f'<stop offset="1" stop-color="{b}"/></linearGradient></defs>'
        f'<rect width="100" height="100" fill="url(#g)"/>'
        f'<rect y="{horizon}" width="100" height="{100 - horizon}" fill="#000" opacity=".35"/>'
        f'<circle cx="{x}" cy="{horizon - size * 0.45:.1f}" r="{size * 0.5:.1f}" fill="{c}" opacity=".9"/>'
        f'<rect x="{x - size * 0.3:.1f}" y="{horizon - size * 0.1:.1f}" width="{size * 0.6:.1f}" '
        f'height="{size * 0.9:.1f}" fill="{c}" opacity=".55"/>{motion}'
        f'<text x="3" y="8" font-size="4.5" fill="#fff" opacity=".8" font-family="monospace">'
        f"{shot['size']} · {shot['camera']} · {shot['seconds']}s</text>"
        f'<text x="3" y="97" font-size="4" fill="#fff" opacity=".7" font-family="monospace">{tag}</text>'
        "</svg>"
    )


async def generate(spec: Spec, job_id: str, shot: dict, attempt: int, speed: float) -> dict:
    """Returns the output dict, or raises Retryable. `speed` scales wall-clock sleep only;
    the recorded latency is the simulated one."""
    ms = latency_ms(spec, job_id, attempt)
    wait = min(ms, spec.timeout_ms) / 1000 * speed
    await asyncio.sleep(wait)
    if ms > spec.timeout_ms:
        raise Retryable(f"timeout after {spec.timeout_ms} ms")
    err = fault(spec, job_id, attempt)
    if err:
        raise Retryable(err)
    return {"latency_ms": ms, "provider": spec.name, "cost_cents": spec.cost_cents(shot["seconds"])}
