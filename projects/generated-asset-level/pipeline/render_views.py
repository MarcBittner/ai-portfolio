import numpy as np, trimesh
from PIL import Image, ImageDraw

def view(name, mesh, colors, yaw, size=360):
    v = np.asarray(mesh.vertices, float); f = np.asarray(mesh.faces)
    c, s = np.cos(yaw), np.sin(yaw)
    R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    t = 0.35
    X = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
    p = v @ R.T @ X.T
    p -= (p.max(0) + p.min(0)) / 2
    k = size * 0.9 / np.ptp(p, axis=0)[:2].max()
    xy = np.stack([p[:, 0] * k + size / 2, size / 2 - p[:, 1] * k], 1)
    n = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    light = 0.55 + 0.45 * np.clip(n @ np.array([0.35, 0.55, 0.76]), 0, 1)
    img = Image.new("RGB", (size * 2, size * 2), (24, 28, 38))
    d = ImageDraw.Draw(img)
    for i in np.argsort(p[f][:, :, 2].mean(1)):
        d.polygon([tuple(q * 2) for q in xy[f[i]]], fill=tuple(int(x) for x in np.clip(colors[i] * light[i], 0, 255)))
    return img.resize((size, size), Image.LANCZOS)

for name in ["relic", "guardian", "pillar", "urn", "explorer"]:
    raw = trimesh.load(f"out/{name}_raw.ply", process=False)
    vc = np.asarray(raw.visual.vertex_colors)[:, :3].astype(float)
    f = np.asarray(raw.faces)
    rm = trimesh.Trimesh(np.asarray(raw.vertices)[:, [1, 2, 0]], f, process=False)
    if rm.volume < 0:
        rm.faces = rm.faces[:, ::-1]
    lod = trimesh.load(f"out/{name}_lod0.glb", force="mesh", process=False)
    atlas = np.array(lod.visual.material.baseColorTexture.convert("RGB"), float)
    uv = lod.visual.uv[lod.faces].mean(1)
    h, w = atlas.shape[:2]
    lc = atlas[np.clip(((1 - uv[:, 1]) * (h - 1)).astype(int), 0, h - 1), np.clip((uv[:, 0] * (w - 1)).astype(int), 0, w - 1)]
    for tag, m, col in [("raw", rm, vc[f].mean(1)), ("game", lod, lc)]:
        a = view(name, m, col, 0.0); b = view(name, m, col, np.pi * 0.8)
        o = Image.new("RGB", (720, 360)); o.paste(a, (0, 0)); o.paste(b, (360, 0))
        o.save(f"out/{name}_{tag}_view.jpg", quality=85)
