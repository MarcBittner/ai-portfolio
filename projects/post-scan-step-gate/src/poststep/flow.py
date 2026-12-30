"""The post-scan screen: which cards a phone gets, and what happens to one made-up scan."""
import hashlib
import random
from dataclasses import dataclass

# First app version on each platform that can draw a video card.
VIDEO_SINCE = {"ios": (9, 4), "android": (9, 2)}
VERSIONS = {"ios": [(9, 1), (9, 3), (9, 4), (9, 6)], "android": [(9, 0), (9, 2), (9, 5)]}
VERSION_SHARE = {"ios": [6, 9, 35, 50], "android": [11, 39, 50]}
SCANS = 6000


@dataclass(frozen=True)
class Change:
    position: str = "after_points"  # before_points | after_points | after_details
    waits: bool = False  # the screen is not drawn until the video offer has loaded
    timeout_ms: int = 800
    old_apps: str = "skip"  # skip | send
    once_per_receipt: bool = True
    percent: int = 5


@dataclass(frozen=True)
class Scan:
    id: str
    platform: str
    version: tuple[int, int]
    base_ms: int
    offer_ms: int
    repeats: bool  # the "video finished" event arrives twice
    watches: bool
    patience: float
    bucket: int


def scans(n: int = SCANS, seed: int = 7) -> list[Scan]:
    rng = random.Random(seed)
    out = []
    for i in range(n):
        platform = "ios" if rng.random() < 0.55 else "android"
        version = rng.choices(VERSIONS[platform], VERSION_SHARE[platform])[0]
        sid = f"scan-{i:05d}"
        out.append(Scan(
            id=sid, platform=platform, version=version,
            base_ms=int(rng.lognormvariate(6.45, 0.28)),
            offer_ms=int(rng.lognormvariate(6.1, 0.75)),
            repeats=rng.random() < 0.02,
            watches=rng.random() < 0.34,
            patience=rng.random(),
            bucket=int(hashlib.sha256(sid.encode()).hexdigest()[:8], 16) % 100,
        ))
    return out


def can_draw_video(platform: str, version: tuple[int, int]) -> bool:
    return version >= VIDEO_SINCE[platform]


def screen(change: Change, platform: str, version: tuple[int, int], offer_ms: int) -> list[str]:
    """Card ids the server sends, in order."""
    cards = ["points", "details", "offers"]
    if change.old_apps == "skip" and not can_draw_video(platform, version):
        return cards
    if offer_ms > change.timeout_ms:
        return cards
    at = {"before_points": 0, "after_points": 1, "after_details": 2}[change.position]
    cards.insert(at, "video")
    return cards


def leave_chance(wait_ms: int, video_first: bool) -> float:
    """Assumed, not measured: chance a person leaves before reaching the receipt details."""
    return min(0.95, 0.04 + 0.00005 * max(0, wait_ms - 600) + (0.08 if video_first else 0.0))


def run_one(change: Change | None, s: Scan) -> dict:
    """One scan with the change (or without it when change is None)."""
    if change is None:
        cards, wait = ["points", "details", "offers"], s.base_ms
    else:
        cards = screen(change, s.platform, s.version, s.offer_ms)
        asked = change.old_apps == "send" or can_draw_video(s.platform, s.version)
        wait = s.base_ms + (min(s.offer_ms, change.timeout_ms) if change.waits and asked else 0)
    video = "video" in cards
    broken = video and not can_draw_video(s.platform, s.version)
    first = video and cards.index("video") < cards.index("details")
    reached = not broken and s.patience >= leave_chance(wait, video and cards[0] == "video")
    watched = video and not broken and s.watches and (reached or first)
    paid = 0
    if watched:
        paid = 2 if s.repeats and not change.once_per_receipt else 1
    return {"cards": cards, "wait_ms": wait, "video": video, "broken": broken, "reached": reached,
            "watched": watched, "paid": paid}


def events(change: Change, platform: str, version: tuple[int, int]) -> list[str]:
    """The event log of one scan whose 'video finished' message is delivered twice."""
    cards = screen(change, platform, version, offer_ms=420)
    log = ["receipt.scanned  r-1001", "points.granted   r-1001  +25", f"screen.sent      {', '.join(cards)}"]
    if "video" not in cards:
        return log + ["(no video card for this app version)"]
    if not can_draw_video(platform, version):
        return log + ["app.error        unknown card 'video': screen stays blank"]
    log += ["video.finished   r-1001", "points.granted   r-1001  +5 (video)", "video.finished   r-1001  (same message again)"]
    log.append("ignored          r-1001 already paid" if change.once_per_receipt else "points.granted   r-1001  +5 (video)  PAID TWICE")
    return log
