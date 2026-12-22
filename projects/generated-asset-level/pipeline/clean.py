import json, numpy as np, trimesh, xatlas, fast_simplification
from PIL import Image
from scipy.spatial import cKDTree
from scipy.ndimage import distance_transform_edt

BUDGET = dict(relic=(2000, 512), guardian=(4000, 512), pillar=(1200, 512), urn=(1000, 256), explorer=(4000, 512))
HEIGHT = dict(relic=0.9, guardian=1.5, pillar=2.6, urn=0.9, explorer=1.4)


def decimate(v, f, target):
    v2, f2 = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), target_reduction=max(0.0, 1 - target / len(f)))
    return np.asarray(v2), np.asarray(f2)


def bake(v, uv, f, tree, colors, size):
    img = np.zeros((size, size, 3), np.float32)
    mask = np.zeros((size, size), bool)
    for tri in f:
        p = np.stack([uv[tri][:, 0], 1 - uv[tri][:, 1]], 1) * (size - 1)
        lo = np.floor(p.min(0)).astype(int); hi = np.ceil(p.max(0)).astype(int)
        xs, ys = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
        d = (p[1, 1] - p[2, 1]) * (p[0, 0] - p[2, 0]) + (p[2, 0] - p[1, 0]) * (p[0, 1] - p[2, 1])
        if abs(d) < 1e-9:
            continue
        a = ((p[1, 1] - p[2, 1]) * (xs - p[2, 0]) + (p[2, 0] - p[1, 0]) * (ys - p[2, 1])) / d
        b = ((p[2, 1] - p[0, 1]) * (xs - p[2, 0]) + (p[0, 0] - p[2, 0]) * (ys - p[2, 1])) / d
        c = 1 - a - b
        inside = (a >= -0.02) & (b >= -0.02) & (c >= -0.02)
        if not inside.any():
            continue
        pos = a[inside, None] * v[tri[0]] + b[inside, None] * v[tri[1]] + c[inside, None] * v[tri[2]]
        _, idx = tree.query(pos, k=3)
        img[ys[inside], xs[inside]] = colors[idx].mean(1)
        mask[ys[inside], xs[inside]] = True
    idx = distance_transform_edt(~mask, return_distances=False, return_indices=True)
    return Image.fromarray(np.clip(img[tuple(idx)], 0, 255).astype(np.uint8))


report = {}
for name, (budget, tex) in BUDGET.items():
    raw = trimesh.load(f"out/{name}_raw.ply", process=False)
    colors = np.asarray(raw.visual.vertex_colors)[:, :3].astype(np.float32)
    v = np.asarray(raw.vertices)[:, [1, 2, 0]].astype(np.float32)
    f = np.asarray(raw.faces)[:, :]
    m = trimesh.Trimesh(v, f, process=False)
    if m.volume < 0:
        f = f[:, ::-1]; m = trimesh.Trimesh(v, f, process=False)
    parts = trimesh.graph.connected_components(m.face_adjacency, nodes=np.arange(len(f)))
    keep = [p for p in parts if len(p) > 0.01 * len(f)]
    fk = f[np.concatenate(keep)]
    used = np.unique(fk)
    remap = np.full(len(v), -1); remap[used] = np.arange(len(used))
    cv, cf, cc = v[used], remap[fk], colors[used]
    scale = HEIGHT[name] / (cv[:, 1].max() - cv[:, 1].min())
    off = np.array([(cv[:, 0].max() + cv[:, 0].min()) / 2, cv[:, 1].min(), (cv[:, 2].max() + cv[:, 2].min()) / 2])
    cv = (cv - off) * scale
    tree = cKDTree(cv)
    lods = []
    for i, target in enumerate([budget, budget // 3, budget // 10]):
        dv, df = decimate(cv, cf, target)
        vmap, nf, uv = xatlas.parametrize(dv.astype(np.float32), df.astype(np.uint32))
        nv = dv[vmap]; nf = nf.astype(np.int64)
        size = tex if i == 0 else tex // 2
        img = bake(nv, uv, nf, tree, cc, size)
        mat = trimesh.visual.material.PBRMaterial(baseColorTexture=img, metallicFactor=0.55 if name == "relic" else 0.0, roughnessFactor=0.35 if name == "relic" else 0.9)
        normals = trimesh.Trimesh(dv, df, process=False).vertex_normals[vmap]
        out = trimesh.Trimesh(nv, nf, process=False, vertex_normals=normals,
                              visual=trimesh.visual.TextureVisuals(uv=uv, material=mat))
        path = f"out/{name}_lod{i}.glb"
        out.export(path, include_normals=True)
        if i == 0:
            img.save(f"out/{name}_atlas.png")
        lods.append(dict(triangles=int(len(nf)), vertices=int(len(nv)), texture=size, bytes=len(open(path, "rb").read())))
    d = trimesh.Trimesh(*decimate(cv, cf, budget), process=True)
    report[name] = dict(raw_triangles=int(len(f)), raw_parts=int(len(parts)), dropped_parts=int(len(parts) - len(keep)),
                        raw_watertight=bool(m.is_watertight), lod0_watertight=bool(d.is_watertight), budget=budget, lods=lods)
    print(name, report[name])
json.dump(report, open("out/meshes.json", "w"), indent=1)
