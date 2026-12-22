import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

from asset_level.app import STATIC, app

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[1]


def manifest() -> dict:
    return client.get("/api/pipeline").json()


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_every_asset_has_one_chosen_candidate_and_reasons_for_the_rest():
    for asset in manifest()["assets"]:
        assert sum(c["chosen"] for c in asset["candidates"]) == 1, asset["id"]
        assert all(c["verdict"] and c["prompt"] for c in asset["candidates"]), asset["id"]


def test_every_picture_named_by_the_pipeline_is_served():
    for asset in manifest()["assets"]:
        for url in [c["image"] for c in asset["candidates"]] + [src for _, src in asset["stages"]]:
            assert client.head(f"/{url}").status_code == 200, url


def test_engine_models_are_inside_their_triangle_budget():
    for asset in manifest()["assets"]:
        if asset["kind"] == "mesh":
            triangles = [lod["triangles"] for lod in asset["mesh"]["lods"]]
            assert triangles[0] <= asset["mesh"]["budget"], asset["id"]
            assert triangles == sorted(triangles, reverse=True), asset["id"]


def test_shipped_models_match_the_recorded_triangle_counts():
    for asset in manifest()["assets"]:
        if asset["kind"] != "mesh":
            continue
        for level, lod in enumerate(asset["mesh"]["lods"]):
            data = (ROOT / "game" / "assets" / f"{asset['id']}_lod{level}.glb").read_bytes()
            gltf = json.loads(data[20 : 20 + int.from_bytes(data[12:16], "little")])
            primitive = gltf["meshes"][0]["primitives"][0]
            assert gltf["accessors"][primitive["indices"]]["count"] // 3 == lod["triangles"]
            assert "TEXCOORD_0" in primitive["attributes"]


def test_engine_files_are_sent_compressed_or_plain_as_asked():
    packed = client.get("/play/index.wasm", headers={"accept-encoding": "gzip"})
    assert packed.headers["content-encoding"] == "gzip"
    assert packed.headers["content-type"] == "application/wasm"
    plain = client.get("/play/index.wasm", headers={"accept-encoding": "identity"})
    assert "content-encoding" not in plain.headers
    assert plain.content[:4] == b"\0asm"


def test_missing_engine_file_is_not_found():
    assert client.get("/play/nothing.js").status_code == 404


def test_page_loads_only_files_that_exist():
    page = (STATIC / "index.html").read_text()
    for url in re.findall(r'(?:src|href)="([^"#]+)"', page):
        assert (STATIC / url).is_file(), url
