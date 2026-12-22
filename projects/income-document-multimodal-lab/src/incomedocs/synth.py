"""Synthetic earnings statements: words with boxes and labels, plus the page image."""
import random
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 480, 560
LABELS = ["other", "borrower", "employer", "pay_date", "gross_pay", "deductions", "net_pay", "ytd_gross"]
FIELDS = LABELS[1:]
SEEN = ("A", "B", "C")
UNSEEN = "D"

FIRST = ["Ana", "Ben", "Carla", "Deon", "Eli", "Farah", "Gus", "Hana", "Ivan", "Jade", "Kofi", "Lena", "Marco", "Nia", "Omar", "Priya", "Quin", "Rosa", "Sam", "Tara"]
LAST = ["Alvarez", "Brooks", "Chen", "Diaz", "Evans", "Fofana", "Gupta", "Hale", "Ito", "Jensen", "Khan", "Lopez", "Moreno", "Ng", "Okafor", "Park", "Reyes", "Shah", "Tran", "Vale"]
CO1 = ["Cedar", "Harbor", "Summit", "Prairie", "Lakeside", "Ironwood", "Bluepeak", "Redfield", "Northgate", "Silvercreek"]
CO2 = ["Logistics", "Dental", "Builders", "Foods", "Labs", "Freight", "Studios", "Energy", "Clinics", "Supply"]


@dataclass
class Word:
    text: str
    x: int
    y: int
    w: int
    h: int
    label: int = 0


@dataclass
class Doc:
    template: str
    words: list
    shaded: tuple | None
    headers: bool


def font(size):
    return ImageFont.load_default(size=size)


def money(v):
    return f"{v:,.2f}"


def make_doc(seed, template=None):
    r = random.Random(seed)
    t = template or r.choice(SEEN)
    words = []

    def put(text, x, y, label="other", size=14):
        for part in text.split("|"):
            w = int(font(size).getlength(part)) + 1
            words.append(Word(part, x, y, w, size + 2, LABELS.index(label)))
            x += w + 6

    jx, jy = r.randint(-10, 10), r.randint(-8, 8)
    emp = f"{r.choice(CO1)}|{r.choice(CO2)}"
    name = f"{r.choice(FIRST)}|{r.choice(LAST)}"
    date = f"{r.randint(1, 12):02d}/{r.randint(1, 28):02d}/2026"
    gross = round(r.uniform(1400, 6800), 2)
    ded = round(gross * r.uniform(0.14, 0.34), 2)
    period = r.randint(2, 24)
    ytd = (round(gross * period, 2), round(ded * period, 2))
    net, ytd_net = round(gross - ded, 2), round(ytd[0] - ytd[1], 2)
    ex, ey = {"A": (30, 24), "B": (250, 24), "C": (30, 50), "D": (170, 30)}[t]
    put(emp, ex + jx, ey + jy, "employer", 18)
    put("Earnings|statement", {"A": 30, "B": 30, "C": 280, "D": 160}[t] + jx, {"A": 52, "B": 56, "C": 24, "D": 62}[t] + jy)
    nx, ny = {"A": (30, 100), "B": (30, 120), "C": (250, 100), "D": (30, 140)}[t]
    put("Employee" if r.random() < 0.6 else "Name", nx + jx, ny + jy)
    put(name, nx + jx + 80, ny + jy, "borrower")
    dx, dy = {"A": (290, 100), "B": (30, 146), "C": (30, 100), "D": (30, 168)}[t]
    put("Pay|date", dx + jx, dy + jy)
    put(date, dx + jx + 76, dy + jy, "pay_date")

    top = {"A": 200, "B": 220, "C": 190, "D": 250}[t] + jy + r.randint(-12, 30)
    lx = {"A": 30, "B": 40, "C": 30, "D": 60}[t] + jx
    cols = [{"A": 200, "B": 220, "C": 210, "D": 230}[t] + jx, {"A": 330, "B": 350, "C": 340, "D": 340}[t] + jx]
    current = r.randint(0, 1)
    headers = r.random() < 0.6
    if headers:
        put("Current" if r.random() < 0.7 else "This|period", cols[current], top - 30)
        put("YTD" if r.random() < 0.7 else "To|date", cols[1 - current], top - 30)
    rows = [("Gross|pay", gross, ytd[0], "gross_pay", "ytd_gross"), ("Total|deductions" if r.random() < 0.5 else "Withholding", ded, ytd[1], "deductions", "other"), ("Net|pay", net, ytd_net, "net_pay", "other")]
    for i, (label, cur, total, cl, tl) in enumerate(rows):
        y = top + i * 34
        put(label, lx, y)
        put(money(cur), cols[current], y, cl)
        put(money(total), cols[1 - current], y, tl)
    shaded = (cols[current] - 8, top - 8, cols[current] + 92, top + 3 * 34 - 8)
    for i in range(r.randint(2, 5)):
        put(r.choice(["Memo|keep|for|records", "Direct|deposit", "Page|1|of|1", "Questions?|Call|payroll", "Hours|80.00", f"Check|{r.randint(1000, 9999)}"]), 30 + jx + r.randint(0, 60), 400 + i * 26)
    words.sort(key=lambda w: (w.y // 8, w.x))
    return Doc(t, words, shaded, headers)


def render(doc, shading=True, noise=0.0):
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    if shading and doc.shaded:
        d.rectangle(doc.shaded, fill=205)
    for w in doc.words:
        d.text((w.x, w.y), w.text, fill=25, font=font(w.h - 2))
    if noise:
        grain = np.random.default_rng(len(doc.words) * 7919 + doc.words[-1].x).normal(128, 90, (H, W))
        im = Image.blend(im, Image.fromarray(grain.clip(0, 255).astype(np.uint8)), noise)
    return im
