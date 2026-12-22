"""Local stand-ins for hosted image, 3D, motion and audio models.

Two versions share one interface: "a" carries typical generative-output defects, "b" respects the
engine constraints. Everything is deterministic in (prompt, budget, version).
"""

import io
import wave
import zlib
from dataclasses import dataclass

import numpy as np
from PIL import Image

VERSIONS = ("a", "b")
COLORS = {
    "emerald": (40, 180, 110), "ruby": (200, 40, 70), "amber": (225, 160, 40), "sapphire": (45, 95, 210),
    "violet": (140, 80, 200), "obsidian": (55, 55, 70), "ice": (160, 210, 235), "moss": (95, 130, 60),
    "sand": (200, 175, 125), "rust": (165, 85, 45), "slate": (110, 120, 135), "gold": (220, 180, 60),
}
TEX = 256
SFX_SECONDS = 0.4
RATE = 22050


@dataclass(frozen=True)
class Brief:
    prompt: str
    tri_budget: int
    version: str

    @property
    def seed(self) -> int:
        return zlib.crc32(self.prompt.strip().lower().encode())

    @property
    def color(self) -> tuple[int, int, int]:
        words = self.prompt.lower().replace(",", " ").split()
        for w in words:
            if w in COLORS:
                return COLORS[w]
        return list(COLORS.values())[self.seed % len(COLORS)]


def _noise(seed: int, size: int, periodic: bool) -> np.ndarray:
    rng = np.random.default_rng(seed)
    out = np.zeros((size, size))
    amp = 1.0
    for cells in (4, 8, 16, 32):
        grid = rng.random((cells + 1, cells + 1))
        if periodic:
            grid[-1, :] = grid[0, :]
            grid[:, -1] = grid[:, 0]
        t = np.arange(size) * cells / size
        i = t.astype(int)
        f = t - i
        f = f * f * (3 - 2 * f)
        a, b = grid[np.ix_(i, i)], grid[np.ix_(i, i + 1)]
        c, d = grid[np.ix_(i + 1, i)], grid[np.ix_(i + 1, i + 1)]
        top = a + (b - a) * f[None, :]
        bot = c + (d - c) * f[None, :]
        out += amp * (top + (bot - top) * f[:, None])
        amp *= 0.55
    out -= out.min()
    return out / max(out.max(), 1e-9)


def png(arr: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, "PNG")
    return buf.getvalue()


def material(brief: Brief, surface: str = "prop") -> dict[str, bytes]:
    """Albedo, tangent-space normal and roughness maps for one surface."""
    seed = brief.seed + (0 if surface == "prop" else 977)
    size = TEX if brief.version == "b" else TEX - 6
    h = _noise(seed, size, periodic=brief.version == "b")
    color = np.array(brief.color, float)
    if surface == "ground":
        color = color * 0.35 + 25
    if brief.version == "a":
        color = color[[1, 2, 0]] * 0.45 + color * 0.55
    shade = 1 + (h - h.mean()) * 0.8
    albedo = np.clip(color[None, None, :] * shade[..., None], 0, 255).astype(np.uint8)
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * size / 40
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * size / 40
    n = np.stack([-dx, dy, np.ones_like(h)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    normal = ((n * 0.5 + 0.5) * 255).astype(np.uint8)
    rough = (np.clip(0.85 - h * 0.45, 0, 1) * 255).astype(np.uint8)
    return {"albedo": png(albedo), "normal": png(normal), "roughness": png(rough)}


def _icosphere(level: int) -> tuple[np.ndarray, np.ndarray]:
    t = (1 + 5**0.5) / 2
    verts = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t),
             (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    verts = [tuple(np.array(v) / np.linalg.norm(v)) for v in verts]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4),
             (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
             (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(level):
        cache: dict[tuple[int, int], int] = {}

        def mid(i: int, j: int, cache: dict = cache) -> int:
            key = (min(i, j), max(i, j))
            if key not in cache:
                m = np.array(verts[i]) + np.array(verts[j])
                verts.append(tuple(m / np.linalg.norm(m)))
                cache[key] = len(verts) - 1
            return cache[key]

        nxt = []
        for a, b, c in faces:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nxt += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = nxt
    return np.array(verts, float), np.array(faces, int)


def _level_for(budget: int) -> int:
    level = 0
    while level < 4 and 20 * 4 ** (level + 1) <= budget:
        level += 1
    return level


def mesh(brief: Brief, shape: str, lod: int = 0) -> dict[str, np.ndarray]:
    """A displaced icosphere ("rock") or a faceted gem ("crystal") with spherical UVs."""
    level = 4 if brief.version == "a" else max(_level_for(brief.tri_budget) - lod, 0)
    verts, faces = _icosphere(level)
    rng = np.random.default_rng(brief.seed + (1 if shape == "rock" else 2))
    bumps = rng.normal(size=(6, 3))
    r = 1 + 0.13 * np.sin(verts @ bumps.T * 2.6).sum(axis=1) / 2
    pos = verts * r[:, None]
    if shape == "crystal":
        pos = verts / np.abs(verts).sum(axis=1)[:, None] * np.array([0.9, 1.7, 0.9])
    if brief.version == "a":
        faces = faces[np.arange(len(faces)) % 97 != 5]

    tri_pos = pos[faces].reshape(-1, 3)
    unit = verts[faces].reshape(-1, 3)
    u = 0.5 + np.arctan2(unit[:, 2], unit[:, 0]) / (2 * np.pi)
    v = np.arccos(np.clip(unit[:, 1], -1, 1)) / np.pi
    u = u.reshape(-1, 3)
    if brief.version == "b":
        pole = np.abs(unit[:, 1]).reshape(-1, 3) > 0.999
        masked = np.ma.array(u, mask=pole)
        wraps = (masked.max(axis=1) - masked.min(axis=1)).filled(0) > 0.5
        u[wraps] = np.where(u[wraps] < 0.5, u[wraps] + 1, u[wraps])
        u = np.where(pole, np.ma.array(u, mask=pole).mean(axis=1).filled(0.5)[:, None], u)
    uv = np.stack([u.reshape(-1), v], axis=1)
    corners = tri_pos.reshape(-1, 3, 3)
    fn = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    return {
        "positions": tri_pos.astype(np.float32),
        "normals": np.repeat(fn, 3, axis=0).astype(np.float32),
        "uvs": uv.astype(np.float32),
        "indices": np.arange(len(tri_pos), dtype=np.uint32),
    }


def sfx(brief: Brief) -> bytes:
    """A pickup chime, 16-bit mono WAV."""
    seconds = SFX_SECONDS if brief.version == "b" else SFX_SECONDS * 2.3
    t = np.arange(int(RATE * seconds)) / RATE
    base = 440 * 2 ** ((brief.seed % 12) / 12)
    tone = np.sin(2 * np.pi * base * t) + 0.6 * np.sin(2 * np.pi * base * 1.5 * t) * (t > 0.08)
    env = np.minimum(t / 0.01, 1) * np.exp(-t * 7) * np.minimum((seconds - t) / 0.02, 1)
    signal = tone * env * (0.45 if brief.version == "b" else 2.2)
    pcm = (np.clip(signal, -1, 1) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


def flipbook(brief: Brief) -> bytes:
    """4x4 burst VFX sheet, RGBA."""
    cell = 128
    sheet = np.zeros((cell * 4, cell * 4, 4), np.uint8)
    rng = np.random.default_rng(brief.seed + 3)
    ang = rng.random(60) * 2 * np.pi
    speed = 0.3 + rng.random(60) * 0.7
    yy, xx = np.mgrid[0:cell, 0:cell]
    for frame in range(16):
        t = (frame + 1) / 16
        alpha = np.zeros((cell, cell))
        fade = 1 - t if brief.version == "b" else 1 - t * 0.4
        for a, s in zip(ang, speed):
            cx = cell / 2 + np.cos(a) * s * t * cell * 0.45
            cy = cell / 2 + np.sin(a) * s * t * cell * 0.45
            alpha = np.maximum(alpha, np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / 14) * fade)
        tile = sheet[frame // 4 * cell:(frame // 4 + 1) * cell, frame % 4 * cell:(frame % 4 + 1) * cell]
        tile[..., :3] = np.clip(np.array(brief.color) * 0.5 + 128, 0, 255).astype(np.uint8)
        tile[..., 3] = (np.clip(alpha, 0, 1) * 255).astype(np.uint8)
    return png(sheet)


def sample_track(n: int = 24) -> list[float]:
    """Heights of a bouncing ball in a synthetic reference clip, tracked from its rendered frames."""
    yy = np.arange(96)[:, None] * np.ones((1, 96))
    heights = []
    for i in range(n):
        cy = 72 - 52 * abs(np.sin(np.pi * i / n))
        frame = ((yy - cy) ** 2 + (np.arange(96)[None, :] - 48) ** 2) < 81
        heights.append(float((yy * frame).sum() / frame.sum()))
    return heights


def motion(brief: Brief, track: list[float] | None = None) -> dict[str, list[float]]:
    """Turn tracked image-space heights (y grows downward) into translation keyframes."""
    ys = np.array(track or sample_track(), float)
    span = max(float(np.ptp(ys)), 1e-9)
    lift = (ys.max() - ys) / span * 0.8
    if brief.version == "b":
        lift = np.append(lift, lift[0])
    else:
        lift = lift + np.linspace(0, 0.5, len(lift))
    times = np.linspace(0, 1.2, len(lift))
    return {"times": times.round(4).tolist(), "lift": lift.round(4).tolist()}
