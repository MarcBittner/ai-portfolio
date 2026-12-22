"""Minimal glTF 2.0 binary writer and reader for single-buffer, uncompressed assets."""

import json
import struct

import numpy as np

FLOAT, UINT32 = 5126, 5125
DTYPES = {5120: "<i1", 5121: "<u1", 5122: "<i2", 5123: "<u2", UINT32: "<u4", FLOAT: "<f4"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def write_glb(name: str, lods: list[dict], maps: dict[str, bytes], motion: dict | None = None) -> bytes:
    blob = bytearray()
    views: list[dict] = []
    accessors: list[dict] = []

    def view(data: bytes) -> int:
        blob.extend(b"\0" * (-len(blob) % 4))
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
        blob.extend(data)
        return len(views) - 1

    def accessor(arr: np.ndarray, kind: str, ctype: int, bounds: bool = False) -> int:
        acc = {"bufferView": view(arr.astype(DTYPES[ctype]).tobytes()), "componentType": ctype,
               "count": len(arr), "type": kind}
        if bounds:
            flat = arr.reshape(len(arr), -1)
            acc["min"], acc["max"] = flat.min(0).tolist(), flat.max(0).tolist()
        accessors.append(acc)
        return len(accessors) - 1

    images = [{"bufferView": view(maps[k]), "mimeType": "image/png", "name": k}
              for k in ("albedo", "normal", "roughness")]
    meshes, nodes = [], []
    for i, m in enumerate(lods):
        prim = {"attributes": {"POSITION": accessor(m["positions"], "VEC3", FLOAT, True),
                               "NORMAL": accessor(m["normals"], "VEC3", FLOAT),
                               "TEXCOORD_0": accessor(m["uvs"], "VEC2", FLOAT)},
                "indices": accessor(m["indices"], "SCALAR", UINT32), "material": 0}
        meshes.append({"name": f"{name}_LOD{i}", "primitives": [prim]})
        nodes.append({"name": f"{name}_LOD{i}", "mesh": i})
    doc = {
        "asset": {"version": "2.0", "generator": "game-asset-forge"},
        "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
        "images": images, "samplers": [{"wrapS": 10497, "wrapT": 10497}],
        "textures": [{"source": i, "sampler": 0} for i in range(3)],
        "materials": [{"name": f"{name}_pbr", "normalTexture": {"index": 1},
                       "pbrMetallicRoughness": {"baseColorTexture": {"index": 0},
                                                "metallicRoughnessTexture": {"index": 2},
                                                "metallicFactor": 0.0}}],
    }
    if motion:
        times = np.array(motion["times"], np.float32)
        moves = np.zeros((len(times), 3), np.float32)
        moves[:, 1] = motion["lift"]
        sampler = {"input": accessor(times, "SCALAR", FLOAT, True), "output": accessor(moves, "VEC3", FLOAT)}
        doc["animations"] = [{"name": "bob", "samplers": [sampler],
                              "channels": [{"sampler": 0, "target": {"node": 0, "path": "translation"}}]}]
    doc["accessors"], doc["bufferViews"] = accessors, views
    blob.extend(b"\0" * (-len(blob) % 4))
    doc["buffers"] = [{"byteLength": len(blob)}]
    head = json.dumps(doc, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    total = 12 + 8 + len(head) + 8 + len(blob)
    return (struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(head), b"JSON") + head
            + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))


def read_glb(data: bytes) -> tuple[dict, bytes]:
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError("not a binary glTF (.glb) file")
    jlen = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + jlen])
    rest = data[20 + jlen:]
    return doc, rest[8:] if len(rest) >= 8 else b""


def read_accessor(doc: dict, blob: bytes, index: int) -> np.ndarray:
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    width = WIDTH[acc["type"]]
    dtype = np.dtype(DTYPES[acc["componentType"]])
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = view.get("byteStride") or dtype.itemsize * width
    count = acc["count"]
    if count < 1 or start + stride * max(count - 1, 0) + dtype.itemsize * width > len(blob):
        raise ValueError("accessor points outside the buffer")
    raw = np.frombuffer(blob, np.uint8)[start:]
    rows = np.stack([raw[i * stride:i * stride + dtype.itemsize * width] for i in range(count)])
    return rows.reshape(-1).view(dtype).reshape(count, width)


def primitives(doc: dict, blob: bytes) -> list[dict]:
    out = []
    for m in doc.get("meshes", []):
        for p in m["primitives"]:
            if p.get("extensions", {}).get("KHR_draco_mesh_compression"):
                raise ValueError("Draco-compressed meshes are not supported; export uncompressed")
            if p.get("mode", 4) != 4:
                continue
            pos = read_accessor(doc, blob, p["attributes"]["POSITION"]).astype(float)
            uv = p["attributes"].get("TEXCOORD_0")
            idx = (read_accessor(doc, blob, p["indices"]).reshape(-1).astype(int)
                   if "indices" in p else np.arange(len(pos)))
            out.append({"name": m.get("name", "mesh"), "positions": pos, "indices": idx,
                        "uvs": None if uv is None else read_accessor(doc, blob, uv).astype(float)})
    return out
