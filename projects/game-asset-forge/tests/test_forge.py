import io
import zipfile

import numpy as np
from fastapi.testclient import TestClient

from game_asset_forge import gates, generators, glb, pipeline
from game_asset_forge.app import app

client = TestClient(app)


def failed(version, budget=1280):
    brief = generators.Brief("emerald crystal shard", budget, version)
    return {(r["asset"], r["gate"]) for r in pipeline.inspect(brief) if not r["pass"]}


def test_candidate_b_passes_every_gate_on_every_stress_brief():
    assert pipeline.stress("b")["failures"] == []


def test_candidate_a_defects_are_each_caught():
    names = {gate for _, gate in failed("a")}
    assert names == {"triangle budget (LOD0)", "watertight", "UV wrap smear", "LOD chain",
                     "power-of-two size", "tiling seam", "colour follows prompt", "effect dies out",
                     "clipping", "length follows request", "animation loops"}


def test_triangle_budget_is_honoured_and_lods_shrink():
    brief = generators.Brief("moss rock", 320, "b")
    doc, blob = glb.read_glb(pipeline.build(brief)["rock.glb"])
    sizes = [len(p["indices"]) // 3 for p in glb.primitives(doc, blob)]
    assert sizes == [320, 80, 20]


def test_motion_follows_the_tracked_clip():
    keys = generators.motion(generators.Brief("x", 320, "b"), [80, 20, 80, 50])
    assert keys["lift"][1] == max(keys["lift"]) and keys["lift"][0] == keys["lift"][-1] == 0


def test_upload_check_reads_an_outside_texture_and_rejects_junk():
    noise = generators.png(np.random.default_rng(1).integers(0, 255, (300, 300, 3), dtype=np.uint8))
    out = client.post("/api/check?kind=png", content=noise).json()["gates"]
    assert [g["pass"] for g in out if g["gate"] == "power-of-two size"] == [False]
    assert client.post("/api/check?kind=glb", content=b"nope").status_code == 422
    assert client.post("/api/check?kind=glb", content=b"x" * (4 * 1024 * 1024 + 1)).status_code == 413


def test_exported_glb_round_trips_through_the_upload_check():
    data = client.get("/api/asset/rock.glb?budget=1280&version=b").content
    out = client.post("/api/check?kind=glb&budget=1280", content=data).json()["gates"]
    assert out and all(g["pass"] for g in out)
    assert gates.check_glb("upload", data, 100)[0]["pass"] is False


def test_pages_pack_and_feedback():
    assert client.get("/health").json() == {"ok": True}
    assert "Game Asset Forge" in client.get("/").text
    pack = zipfile.ZipFile(io.BytesIO(client.get("/api/pack.zip").content))
    assert set(pack.namelist()) == set(pipeline.FILES)
    assert "tiling seam" in client.get("/api/feedback?version=a").text
    assert client.get("/api/asset/nope.png").status_code == 404
