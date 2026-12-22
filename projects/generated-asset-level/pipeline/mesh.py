import json, sys, time, types, numpy as np, torch
from PIL import Image
from skimage import measure
stub = types.ModuleType("torchmcubes")
def mc(vol, level):
    v, f, _, _ = measure.marching_cubes(vol.detach().cpu().numpy(), level)
    return torch.from_numpy(v[:, ::-1].copy()).float(), torch.from_numpy(f.copy()).long()
stub.marching_cubes = mc
sys.modules["torchmcubes"] = stub
sys.path.insert(0, "triposr"); from tsr.system import TSR
from tsr.utils import resize_foreground
from rembg import remove, new_session

PICKS = dict(relic="34", guardian="143", pillar="53", urn="62", explorer="71")
if sys.argv[1:]:
    PICKS = dict(a.split("=") for a in sys.argv[1:])
sess = new_session("u2net")
model = TSR.from_pretrained("stabilityai/TripoSR", config_name="config.yaml", weight_name="model.ckpt")
model.renderer.set_chunk_size(8192); model.to("cuda")
for name, seed in PICKS.items():
    t = time.time()
    rgba = remove(Image.open(f"out/{name}_{seed}.png").convert("RGB"), session=sess)
    rgba = resize_foreground(rgba, 0.85)
    a = np.array(rgba).astype(np.float32) / 255
    rgb = Image.fromarray(((a[..., :3] * a[..., 3:] + 0.5 * (1 - a[..., 3:])) * 255).astype(np.uint8))
    rgba.save(f"out/{name}_cut.png")
    with torch.no_grad():
        codes = model([rgb], device="cuda")
    mesh = model.extract_mesh(codes, True, resolution=256)[0]
    mesh.export(f"out/{name}_raw.ply")
    print(name, seed, len(mesh.faces), round(time.time() - t, 1), flush=True)
