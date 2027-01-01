"""Turns the raw renders into phone files: picture faults, recompression and the camera date. Needs Pillow.

python3 tools/finish.py <raw folder> <plan.json> <output folder>
"""
import json
import pathlib
import sys

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

raw, plan, out = (pathlib.Path(a) for a in sys.argv[1:4])
out.mkdir(parents=True, exist_ok=True)
for p in json.loads(plan.read_text()):
    r = p["r"]
    im = Image.open(raw / p["render"]).convert("RGB")
    if r.get("dark"):
        im = ImageEnhance.Brightness(im).enhance(0.16)
    if r.get("blur"):
        im = im.filter(ImageFilter.GaussianBlur(9))
    if r.get("print"):  # a phone picture of a paper photo on a table
        paper = Image.new("RGB", (760, 1010), "#efe9dc")
        paper.paste(ImageEnhance.Color(im).enhance(0.55), (20, 20))
        table = Image.new("RGB", (900, 1200), "#8a6f54")
        for y in range(0, 1200, 46):
            ImageDraw.Draw(table).line([(0, y), (900, y + 30)], fill="#7c6249", width=5)
        table.paste(paper, (70, 95))
        im = table.rotate(2, resample=Image.BICUBIC, fillcolor="#8a6f54").crop((30, 40, 870, 1160)).resize((720, 960))
    quality = 84
    if r.get("chat"):  # a chat app makes the picture smaller and drops the camera data
        im, quality = im.resize((600, 800)), 62
    exif = Image.Exif()
    if p.get("camera"):
        exif[0x0110] = "Sample phone"
        day, clock = p["camera"].split("T")
        exif.get_ifd(0x8769)[0x9003] = f"{day.replace('-', ':')} {clock}"
    im.save(out / p["name"], quality=quality, exif=exif.tobytes() if p.get("camera") else b"")
