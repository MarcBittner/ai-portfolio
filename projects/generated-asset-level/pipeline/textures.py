import json, numpy as np
from PIL import Image

PICKS = dict(ground="14", wall="22")


def seam(a):
    a = a.astype(np.float32)
    inner = (np.abs(np.diff(a, axis=1)).mean() + np.abs(np.diff(a, axis=0)).mean()) / 2
    edge = (np.abs(a[:, 0] - a[:, -1]).mean() + np.abs(a[0] - a[-1]).mean()) / 2
    return round(float(edge / inner), 2)


report = {}
for name, seeds in dict(ground=[11, 12, 13, 14], wall=[21, 22, 23, 24]).items():
    for s in seeds:
        report[f"{name}_{s}"] = seam(np.array(Image.open(f"out/{name}_{s}.png")))
    report[f"{name}_{seeds[0]}_nowrap"] = seam(np.array(Image.open(f"out/{name}_{seeds[0]}_nowrap.png")))
for name, s in PICKS.items():
    im = Image.open(f"out/{name}_{s}.png").convert("RGB")
    h = np.array(im.convert("L"), np.float32) / 255
    dx = np.roll(h, -1, 1) - np.roll(h, 1, 1)
    dy = np.roll(h, -1, 0) - np.roll(h, 1, 0)
    n = np.dstack([-dx * 3, dy * 3, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    im.save(f"out/{name}_albedo.jpg", quality=88)
    Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(f"out/{name}_normal.jpg", quality=90)
    Image.fromarray((np.clip(0.95 - h * 0.35, 0, 1) * 255).astype(np.uint8)).save(f"out/{name}_rough.jpg", quality=88)
json.dump(report, open("out/seams.json", "w"), indent=1)
print(report)
