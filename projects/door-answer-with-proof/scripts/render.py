"""Draw every sheet and picture from data/plan.json and record where each thing was drawn.

Build-time only (needs Pillow and the DejaVu fonts). The PNG files and elements.json are committed,
so the pixels a model reads are the pixels the visitor sees.
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1] / "src" / "doorproof"
PLAN = json.loads((ROOT / "data" / "plan.json").read_text())
FONTS = Path("/usr/share/fonts/truetype/dejavu")
INK, PAPER, FAINT = "#1d2733", "#ffffff", "#c3ccd6"


class Canvas:
    def __init__(self, source, w, h, bg=PAPER):
        self.source = source
        self.img = Image.new("RGB", (w, h), bg)
        self.d = ImageDraw.Draw(self.img)
        self.elements = []

    def mark(self, box, text, kind="text"):
        self.elements.append({"source": self.source, "box": [round(v) for v in box], "text": text, "kind": kind})

    def text(self, x, y, s, size=20, bold=False, fill=INK, anchor="la", mark=False):
        font = ImageFont.truetype(str(FONTS / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size)
        self.d.text((x, y), s, font=font, fill=fill, anchor=anchor)
        box = self.d.textbbox((x, y), s, font=font, anchor=anchor)
        if mark:
            self.mark((box[0] - 4, box[1] - 4, box[2] + 4, box[3] + 4), s)
        return box

    def save(self):
        self.img.save(ROOT / "evidence" / f"{self.source}.png", optimize=True)
        return {"width": self.img.width, "height": self.img.height, "elements": self.elements}


def title_block(c, number, name):
    w, h = c.img.size
    c.d.rectangle((14, 14, w - 15, h - 15), outline=INK, width=2)
    c.d.line((14, h - 70, w - 15, h - 70), fill=INK, width=2)
    c.text(30, h - 54, "SAMPLE BUILDING (made up)", 18)
    c.text(w - 30, h - 54, f"{number}  {name}", 20, bold=True, anchor="ra", mark=True)


def floor_plan():
    c = Canvas("plan", 1000, 700)
    d = c.d
    d.rectangle((60, 70, 940, 560), outline=INK, width=8)
    d.line((60, 330, 940, 330), fill=INK, width=8)
    for x in (353, 646):
        d.line((x, 70, x, 330), fill=INK, width=8)
    c.text(500, 440, "CORRIDOR", 26, anchor="mm", mark=True)
    c.text(500, 36, "LEVEL 2", 24, bold=True, anchor="mm", mark=True)
    for x, mark_ in ((206, "D201"), (500, "D202"), (793, "D203")):
        door = PLAN["doors"][mark_]
        c.text(x, 150, door["room"], 24, bold=True, anchor="mm", mark=True)
        # opening, leaf drawn open into the corridor, and swing arc
        d.line((x - 50, 330, x + 50, 330), fill=PAPER, width=10)
        d.line((x - 50, 330, x - 50, 430), fill=INK, width=4)
        d.arc((x - 150, 230, x + 50, 430), 0, 90, fill=INK, width=2)
        c.mark((x - 55, 325, x + 55, 432), "door", "symbol")
        c.text(x, 292, mark_, 22, bold=True, anchor="mm", mark=True)
        c.text(x + 40, 362, f"{door['drawn']['width']} mm", 18, mark=True)
    for i in range(8):
        d.line((75, 90 + i * 14, 140, 90 + i * 14), fill=FAINT, width=2)
    title_block(c, "A-201", "LEVEL 2 FLOOR PLAN")
    return c.save()


def schedule():
    c = Canvas("schedule", 1000, 520)
    c.text(40, 40, "DOOR SCHEDULE, LEVEL 2", 28, bold=True, mark=True)
    heads = ["MARK", "ROOM", "WIDTH", "FIRE RATING", "CLOSER", "HARDWARE", "VISION PANEL"]
    xs = [30, 112, 318, 420, 578, 676, 822, 972]
    top, row = 110, 64
    for i, head in enumerate(heads):
        c.text((xs[i] + xs[i + 1]) / 2, top + row / 2, head, 16, bold=True, anchor="mm", mark=True)
        c.mark((xs[i] + 3, top + 3, xs[i + 1] - 3, top + row - 3), head, "cell")
    for n, (mark_, door) in enumerate(PLAN["doors"].items(), start=1):
        drawn = door["drawn"]
        cells = [mark_, door["room"], f"{drawn['width']} mm", drawn["rating"], drawn["closer"], drawn["hardware"],
                 drawn["panel"]]
        y = top + n * row
        for i, cell in enumerate(cells):
            c.text((xs[i] + xs[i + 1]) / 2, y + row / 2, cell, 16, anchor="mm", mark=True)
            c.mark((xs[i] + 3, y + 3, xs[i + 1] - 3, y + row - 3), f"{mark_} {heads[i]} {cell}", "cell")
        c.mark((xs[0], y, xs[-1], y + row), " ".join(cells), "row")
    for n in range(5):
        c.d.line((xs[0], top + n * row, xs[-1], top + n * row), fill=INK, width=2)
    for x in xs:
        c.d.line((x, top, x, top + 4 * row), fill=INK, width=2)
    title_block(c, "A-601", "DOOR SCHEDULE")
    return c.save()


def spec():
    c = Canvas("spec", 900, 620)
    s = PLAN["spec"]
    c.text(40, 40, f"SECTION {s['number']}", 26, bold=True, mark=True)
    c.text(40, 80, s["title"], 22, bold=True, mark=True)
    y = 150
    for number, line in s["clauses"]:
        if number in ("2.1", "3.1"):
            c.text(40, y, "PART 2  PRODUCTS" if number == "2.1" else "PART 3  EXECUTION", 20, bold=True)
            y += 46
        c.text(40, y, number, 19, bold=True)
        box = c.text(100, y, line, 19)
        c.mark((36, box[1] - 5, box[2] + 5, box[3] + 5), f"{number} {line}", "clause")
        y += 54
    c.text(450, 592, "Made-up specification page", 15, anchor="mm")
    return c.save()


def door_scene(source, mark_, open_leaf=False, tape=False):
    door = PLAN["doors"][mark_]
    built = door["built"]
    c = Canvas(source, 800, 600, "#d9d5cb")
    d = c.d
    d.rectangle((0, 520, 800, 600), fill="#8d8a84")
    left, right, top, bottom = 250, 490, 80, 520
    d.rectangle((left - 18, top - 18, right + 18, bottom), fill="#5d6773")
    c.mark((left - 18, top - 18, right + 18, bottom), "frame", "symbol")
    if open_leaf:
        d.rectangle((left, top, right, bottom), fill="#3b3a38")
        leaf = [(left, top), (left + 150, top + 34), (left + 150, bottom + 26), (left, bottom)]
        d.polygon(leaf, fill="#9aa7b4", outline=INK)
        leaf_right = left + 150
        c.mark((left, top, leaf_right, bottom + 26), "door", "symbol")
    else:
        d.rectangle((left, top, right, bottom), fill="#9aa7b4", outline=INK, width=2)
        leaf_right = right
        c.mark((left, top, right, bottom), "door", "symbol")
    if built["panel"]:
        d.rectangle((405, 150, 455, 300), fill="#cfe6f2", outline=INK, width=4)
        c.mark((405, 150, 455, 300), "vision panel", "symbol")
    if built["closer"]:
        y = top + 24 + (12 if open_leaf else 0)
        d.rectangle((left + 16, y, left + 96, y + 26), fill="#2f353d")
        d.line((left + 80, y + 4, left + 138, top - 8), fill="#2f353d", width=8)
        c.mark((left + 16, top - 12, left + 142, y + 26), "door closer", "symbol")
    if built["hardware"] == "push bar":
        d.rounded_rectangle((270, 335, 470, 362), 8, fill="#e4e7ea", outline=INK, width=3)
        c.mark((270, 335, 470, 362), "push bar", "symbol")
    else:
        hx = leaf_right - 52
        d.ellipse((hx + 20, 318, hx + 44, 342), fill="#e4e7ea", outline=INK, width=2)
        d.rounded_rectangle((hx - 14, 325, hx + 34, 336), 5, fill="#e4e7ea", outline=INK, width=2)
        c.mark((hx - 16, 316, hx + 46, 344), "lever handle", "symbol")
    if built["wedge"]:
        d.polygon([(left + 112, bottom + 34), (left + 198, bottom + 34), (left + 112, bottom + 4)],
                  fill="#b07a35", outline=INK)
        c.mark((left + 112, bottom + 4, left + 198, bottom + 34), "wedge", "symbol")
    d.rectangle((548, 190, 750, 262), fill="#1f4e79")
    name, number = door["room"].rsplit(" ", 1)
    c.text(649, 212, name, 22, bold=True, fill="#ffffff", anchor="mm")
    c.text(649, 244, number, 22, bold=True, fill="#ffffff", anchor="mm")
    c.mark((548, 190, 750, 262), door["room"], "sign")
    if tape:
        # a tape held across the clear opening, its reading flagged
        d.rectangle((left, 424, right, 444), fill="#f2c230", outline=INK, width=2)
        for x in range(left + 8, right, 14):
            d.line((x, 424, x, 432), fill=INK, width=2)
        d.rectangle((560, 410, 710, 458), fill=PAPER, outline=INK, width=2)
        d.line((right, 434, 560, 434), fill=INK, width=2)
        c.text(635, 434, f"{built['width']} mm", 26, bold=True, anchor="mm")
        c.mark((560, 410, 710, 458), f"{built['width']} mm", "tape")
    c.text(16, 570, "Drawn scene, not a photograph", 15, fill=PAPER)
    return c.save()


def label_closeup():
    built = PLAN["doors"]["D201"]["built"]
    c = Canvas("stair_label", 800, 600, "#9aa7b4")
    d = c.d
    d.rectangle((0, 0, 150, 600), fill="#5d6773")
    d.rectangle((150, 0, 190, 600), fill="#3b3a38")
    for y in (70, 440):
        d.rectangle((196, y, 250, y + 110), fill="#c9ced4", outline=INK, width=2)
        for k in range(3):
            d.ellipse((214, y + 14 + 36 * k, 232, y + 32 + 36 * k), outline=INK, width=2)
    d.rounded_rectangle((300, 200, 680, 400), 14, fill="#d8c790", outline=INK, width=4)
    c.text(490, 240, "FIRE DOOR", 34, bold=True, anchor="mm", mark=True)
    c.text(490, 300, f"RATING {built['rating']}", 38, bold=True, anchor="mm", mark=True)
    c.text(490, 358, "MADE-UP LABEL  DOOR D201", 18, anchor="mm", mark=True)
    c.mark((300, 200, 680, 400), f"FIRE DOOR RATING {built['rating']} MADE-UP LABEL DOOR D201", "plate")
    c.text(16, 570, "Drawn scene, not a photograph", 15, fill=PAPER)
    return c.save()


if __name__ == "__main__":
    out = {
        "plan": floor_plan(),
        "schedule": schedule(),
        "spec": spec(),
        "stair_door": door_scene("stair_door", "D201"),
        "stair_label": label_closeup(),
        "elec_door": door_scene("elec_door", "D202", open_leaf=True, tape=True),
        "store_door": door_scene("store_door", "D203"),
    }
    (ROOT / "data" / "elements.json").write_text(json.dumps(out, indent=1) + "\n")
