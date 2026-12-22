"""Engine-readiness gates. Each returns a measured value against a limit, tagged by feedback axis."""

import io
import wave

import numpy as np
from PIL import Image

from . import glb

QUALITY, CONTROL, FIT = "quality", "controllability", "pipeline fit"


def gate(asset: str, name: str, axis: str, value: float, limit: float, ok: bool, unit: str, fix: str) -> dict:
    return {"asset": asset, "gate": name, "axis": axis, "value": round(float(value), 4), "limit": limit,
            "unit": unit, "pass": bool(ok), "fix": fix}


def check_glb(asset: str, data: bytes, tri_budget: int) -> list[dict]:
    doc, blob = glb.read_glb(data)
    prims = glb.primitives(doc, blob)
    if not prims:
        raise ValueError("no triangle meshes in file")
    lod0 = prims[0]
    pos, idx = lod0["positions"], lod0["indices"]
    if len(idx) % 3 or len(idx) == 0 or idx.min() < 0 or idx.max() >= len(pos):
        raise ValueError("triangle indices are malformed")
    tris = idx.reshape(-1, 3)
    _, weld = np.unique(np.round(pos, 4), axis=0, return_inverse=True)
    w = weld.reshape(-1)[tris]
    edges = np.sort(np.concatenate([w[:, [0, 1]], w[:, [1, 2]], w[:, [2, 0]]]), axis=1)
    _, counts = np.unique(edges, axis=0, return_counts=True)
    open_edges = int((counts != 2).sum())
    c = pos[tris]
    areas = np.linalg.norm(np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]), axis=1) / 2
    out = [
        gate(asset, "triangle budget (LOD0)", CONTROL, len(tris), tri_budget, len(tris) <= tri_budget, "tris",
             "pass the budget to the model or add a decimation step before import"),
        gate(asset, "watertight", QUALITY, open_edges, 0, open_edges == 0, "open or non-manifold edges",
             "fill holes before collision or lightmap baking"),
        gate(asset, "degenerate triangles", QUALITY, int((areas < 1e-9).sum()), 0, (areas >= 1e-9).all(),
             "tris", "merge by distance and dissolve zero-area faces"),
    ]
    uvs = lod0["uvs"]
    if uvs is None:
        out.append(gate(asset, "UVs present", FIT, 0, 1, False, "UV sets", "unwrap before texturing"))
    else:
        smeared = int((np.ptp(uvs[tris][..., 0], axis=1) > 0.5).sum())
        out.append(gate(asset, "UV wrap smear", QUALITY, smeared, 0, smeared == 0, "tris",
                        "split vertices on the UV seam instead of interpolating across the atlas"))
    if asset != "upload":
        out.append(gate(asset, "LOD chain", FIT, len(prims), 3, len(prims) >= 3, "meshes",
                        "ship LOD0-2 so the engine can switch by distance"))
    return out


def check_texture(asset: str, data: bytes) -> list[dict]:
    with Image.open(io.BytesIO(data)) as img:
        if img.width * img.height > 4096 * 4096:
            raise ValueError("texture is larger than 4096 x 4096")
        w, h = img.size
        a = np.asarray(img.convert("RGB"), float)
    pot = all(n & (n - 1) == 0 for n in (w, h))
    seams = []
    for axis in (0, 1):
        inner = np.abs(np.diff(a, axis=axis)).mean()
        edge = np.abs(a.take(0, axis) - a.take(-1, axis)).mean()
        seams.append(edge / max(inner, 0.5))
    seam = max(seams)
    return [
        gate(asset, "power-of-two size", FIT, max(w, h), 1, pot, "px",
             "resample to a power of two for mipmaps and block compression"),
        gate(asset, "tiling seam", QUALITY, seam, 2.0, seam <= 2.0, "x interior step",
             "request a tileable output or run a seam-blend pass"),
    ]


def check_color(asset: str, data: bytes, want: tuple[int, int, int]) -> list[dict]:
    mean = np.asarray(Image.open(io.BytesIO(data)).convert("RGB"), float).reshape(-1, 3).mean(0)
    dist = float(np.linalg.norm(mean - np.array(want)))
    return [gate(asset, "colour follows prompt", CONTROL, dist, 30, dist <= 30, "RGB distance",
                 "hue drifts from the named colour; needs a colour-reference input or a grade pass")]


def check_wav(asset: str, data: bytes, seconds: float) -> list[dict]:
    with wave.open(io.BytesIO(data)) as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()), "<i2")
        dur = w.getnframes() / w.getframerate()
    clipped = float((np.abs(pcm.astype(int)) >= 32700).mean() * 100)
    return [
        gate(asset, "clipping", QUALITY, clipped, 0.1, clipped <= 0.1, "% samples",
             "leave headroom; normalise to -3 dBFS before import"),
        gate(asset, "length follows request", CONTROL, dur, round(seconds * 1.15, 3), dur <= seconds * 1.15,
             "s", "honour a duration parameter or trim on import"),
    ]


def check_flipbook(asset: str, data: bytes) -> list[dict]:
    a = np.asarray(Image.open(io.BytesIO(data)).convert("RGBA"), float)
    last = a[a.shape[0] * 3 // 4:, a.shape[1] * 3 // 4:, 3].max() / 255
    return [gate(asset, "effect dies out", QUALITY, last, 0.2, last <= 0.2, "alpha in last frame",
                 "final frame must reach near-zero alpha or the particle pops off")]


def check_loop(asset: str, motion: dict) -> list[dict]:
    gap = abs(motion["lift"][-1] - motion["lift"][0])
    return [gate(asset, "animation loops", FIT, gap, 0.02, gap <= 0.02, "units of drift",
                 "close the cycle: last key must match the first and root drift be removed")]
