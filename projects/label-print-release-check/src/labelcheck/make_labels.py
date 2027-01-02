"""The label maker: prints made-up labels, some of them faulty, and photographs them with a program.

It knows the right answer for every label and writes it to its own file. The checker imports
nothing from here and never opens that file.
"""

import json
import random
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from . import artwork
from .artwork import HEIGHT, INK, PAPER, WIDTH

PHOTO = (700, 460)

# Everyday disturbances, drawn at random for every label.
RANGES = {
    "blur_sigma": (0.4, 1.0),
    "noise_sd": (1.5, 4.5),
    "corner_jitter": (0.0, 0.02),
    "rotation_deg": (-3.0, 3.0),
    "light_drop": (0.0, 0.12),
    "ink_spread": (-0.2, 0.4),
    "jpeg_quality": (76, 92),
    "brightness": (0.88, 0.95),
    "print_offset_px": (-1.0, 1.0),
}
# How strong a fault is: 1 is the character fully changed or the ink fully gone.
SEVERITY = {
    "broken": (0.35, 1.0),
    "sign": (0.45, 1.0),
    "pale": (0.30, 0.70),
    "smear": (0.30, 0.85),
}
FAULTS = ("broken", "sign", "pale", "smear", "mismatch", "old_artwork")
ODD = ("tilted", "uneven_light", "glare_beside", "shifted", "heavy_ink", "margin_speck")
SWAPS = {"8": "369", "3": "8", "6": "85", "5": "6", "0": "8", "9": "85"}
REQUIRED = ("device", "lot", "expiry", "storage")
VALUE_START = {"device": 5, "lot": 4, "expiry": 7, "storage": 6}


def _array(image: Image.Image) -> np.ndarray:
    return np.asarray(image, dtype=np.float32).copy()


def _blend(image: np.ndarray, mask: np.ndarray, level: float, strength: float) -> None:
    weight = mask * strength
    image += (level - image) * weight


def _cells(record: dict, field: str) -> list[artwork.Cell]:
    return [c for c in artwork.cells(record) if c.field == field]


def _bump(value: str, position: int, step: int) -> str:
    digit = (int(value[position]) + step) % 10
    return value[:position] + str(digit) + value[position + 1 :]


def _field_mask(cell: artwork.Cell, part: np.ndarray) -> np.ndarray:
    mask = np.zeros((HEIGHT, WIDTH), np.float32)
    mask[cell.y : cell.y + cell.h, cell.x : cell.x + cell.w] = part
    return mask


def _break_character(image: np.ndarray, record: dict, rng: random.Random, strength: float) -> None:
    choices = [c for f in REQUIRED for c in _cells(record, f)[VALUE_START[f] :] if c.char in SWAPS]
    cell = rng.choice(choices)
    other = rng.choice(SWAPS[cell.char])
    have = np.asarray(artwork.glyph(cell.char, cell.size), np.float32) / 255
    want = np.asarray(artwork.glyph(other, cell.size), np.float32) / 255
    grown = np.ones((3, 3), np.uint8)
    lost = np.clip(have - cv2.dilate(want, grown), 0, 1)
    gained = np.clip(want - cv2.dilate(have, grown), 0, 1)
    _blend(image, _field_mask(cell, cv2.dilate(lost, grown)), PAPER, strength)
    _blend(image, _field_mask(cell, gained), INK, strength)


def _fade_sign(image: np.ndarray, record: dict, rng: random.Random, strength: float) -> None:
    cell = rng.choice([c for c in _cells(record, "storage") if c.char in "-."])
    _blend(image, _field_mask(cell, np.ones((cell.h, cell.w), np.float32)), PAPER, strength)


def _pale_band(image: np.ndarray, record: dict, rng: random.Random, strength: float) -> None:
    field = rng.choice(REQUIRED)
    cells = _cells(record, field)[VALUE_START[field] :]
    start = rng.uniform(cells[0].x, cells[-1].x - 40)
    wide = rng.uniform(30, 110)
    columns = np.arange(WIDTH, dtype=np.float32)
    ramp = np.clip(np.minimum(columns - start, start + wide - columns) / 8, 0, 1)
    mask = np.zeros((HEIGHT, WIDTH), np.float32)
    mask[cells[0].y - 6 : cells[0].y + cells[0].h + 6] = ramp
    _blend(image, mask, PAPER, strength)


def _smear(image: np.ndarray, record: dict, rng: random.Random, strength: float) -> None:
    field = rng.choice((*REQUIRED, "symbol"))
    if field == "symbol":
        x, y, w, h = artwork.SYMBOL_BOX
        cx, cy = rng.uniform(x + 30, x + w - 30), rng.uniform(y + 30, y + h - 30)
    else:
        cell = rng.choice(_cells(record, field)[VALUE_START[field] :])
        cx, cy = cell.x + cell.w / 2, cell.y + cell.h / 2
    mask = np.zeros((HEIGHT, WIDTH), np.float32)
    axes = (int(rng.uniform(14, 40)), int(rng.uniform(7, 16)))
    cv2.ellipse(mask, (int(cx), int(cy)), axes, rng.uniform(-25, 25), 0, 360, 1.0, -1)
    _blend(image, cv2.GaussianBlur(mask, (0, 0), 4), INK + 30, strength)


def _printed(record: dict, fault: str | None, rng: random.Random) -> np.ndarray:
    """The ink on the label, with the fault the press left on it."""
    text = dict(record)
    coded = dict(record)
    if fault == "mismatch":
        step = rng.randint(1, 8)
        field, position = rng.choice((("lot", 7), ("lot", 5), ("expiry", 3), ("expiry", 9)))
        who = rng.choice(("text", "code", "both"))
        if who in ("text", "both"):
            text[field] = _bump(record[field], position, step)
        if who in ("code", "both"):
            coded[field] = _bump(record[field], position, step)
    if fault == "old_artwork":
        text["artwork"] = "B"
    content = artwork.symbol_content(coded["gtin"], coded["expiry"], coded["lot"])
    image = _array(artwork.render(text, content))
    if fault in SEVERITY:
        strength = rng.uniform(*SEVERITY[fault])
        damage = {"broken": _break_character, "sign": _fade_sign, "pale": _pale_band, "smear": _smear}
        damage[fault](image, record, rng, strength)
    return image


def _shift(image: np.ndarray, dx: float, dy: float) -> np.ndarray:
    """Moves the print on the label; the label's edge stays where it is."""
    frame = 14
    inner = image[frame:-frame, frame:-frame]
    matrix = np.float32([[1, 0, dx], [0, 1, dy]])
    out = image.copy()
    out[frame:-frame, frame:-frame] = cv2.warpAffine(
        inner, matrix, (inner.shape[1], inner.shape[0]), borderValue=float(PAPER)
    )
    return out


def _spread(image: np.ndarray, amount: float) -> np.ndarray:
    kernel = np.ones((3, 3), np.uint8)
    # Ink is dark, so eroding the picture makes the ink grow.
    other = cv2.erode(image, kernel) if amount > 0 else cv2.dilate(image, kernel)
    return image + (other - image) * min(abs(amount), 1.0)


def _light(shape: tuple, drop: float, angle: float) -> np.ndarray:
    ys, xs = np.mgrid[0 : shape[0], 0 : shape[1]].astype(np.float32)
    along = xs / shape[1] * np.cos(angle) + ys / shape[0] * np.sin(angle)
    along = (along - along.min()) / (along.max() - along.min())
    return 1 - drop * along


def photograph(printed: np.ndarray, rng: random.Random, roll: dict, odd: str | None) -> np.ndarray:
    def pick(name: str) -> float:
        low, high = RANGES[name]
        return rng.uniform(low, high)

    image = printed
    if odd == "margin_speck":
        image = image.copy()
        where = rng.choice(((24, rng.randint(60, 500)), (rng.randint(620, 860), 540), (876, rng.randint(350, 500))))
        cv2.circle(image, where, rng.randint(2, 4), float(INK), -1)
    offset = (pick("print_offset_px"), pick("print_offset_px"))
    if odd == "shifted":
        # 0.3 mm on a 100 mm label drawn 900 pixels wide is 2.7 pixels.
        angle = rng.uniform(0, 2 * np.pi)
        offset = (2.7 * np.cos(angle), 2.7 * np.sin(angle))
    image = _shift(image, *offset)
    spread = pick("ink_spread") + roll["ink_bias"]
    if odd == "heavy_ink":
        spread = rng.uniform(0.6, 1.0)
    image = _spread(image, spread)

    width, height = PHOTO
    scale = rng.uniform(0.70, 0.73)
    w, h = WIDTH * scale, HEIGHT * scale
    rotation = pick("rotation_deg")
    if odd == "tilted":
        rotation = rng.choice((-1, 1)) * rng.uniform(5.0, 8.0)
    turn = np.radians(rotation)
    corners = np.float32([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]])
    rotate = np.float32([[np.cos(turn), -np.sin(turn)], [np.sin(turn), np.cos(turn)]])
    jitter = RANGES["corner_jitter"][1] * width
    moved = corners @ rotate.T + [width / 2 + rng.uniform(-8, 8), height / 2 + rng.uniform(-6, 6)]
    moved = np.float32(moved + [[rng.uniform(-jitter, jitter) for _ in range(2)] for _ in range(4)])
    source = np.float32([[0, 0], [WIDTH, 0], [WIDTH, HEIGHT], [0, HEIGHT]])
    matrix = cv2.getPerspectiveTransform(source, moved)
    table = roll["table"]
    photo = cv2.warpPerspective(image, matrix, PHOTO, flags=cv2.INTER_LINEAR, borderValue=table)
    photo *= pick("brightness")

    drop = pick("light_drop")
    if odd == "uneven_light":
        drop = rng.uniform(0.22, 0.34)
    photo *= _light(photo.shape, drop, roll["light_angle"] + rng.uniform(-0.4, 0.4))
    if odd == "glare_beside":
        spot = np.float32([[[rng.uniform(690, 820), rng.uniform(390, 490)]]])
        cx, cy = cv2.perspectiveTransform(spot, matrix)[0][0]
        glare = np.zeros_like(photo)
        cv2.ellipse(glare, (int(cx), int(cy)), (rng.randint(28, 55), rng.randint(18, 34)), 20, 0, 360, 1.0, -1)
        photo += (255 - photo) * np.clip(cv2.GaussianBlur(glare, (0, 0), 9) * 1.3, 0, 1)
    photo = cv2.GaussianBlur(photo, (0, 0), pick("blur_sigma"))
    noise = np.random.default_rng(rng.getrandbits(32)).normal(0, pick("noise_sd"), photo.shape)
    photo = np.clip(photo + noise, 0, 255).astype(np.uint8)
    quality = int(pick("jpeg_quality"))
    ok, data = cv2.imencode(".jpg", photo, [cv2.IMWRITE_JPEG_QUALITY, quality])
    assert ok
    return cv2.imdecode(data, cv2.IMREAD_GRAYSCALE)


def roll_plan(rng: random.Random, faults: list[str], odd: list[str], size: int) -> list[tuple]:
    plan = [(fault, None) for fault in faults] + [(None, kind) for kind in odd]
    plan += [(None, None)] * (size - len(plan))
    rng.shuffle(plan)
    return plan


def roll_settings(rng: random.Random) -> dict:
    """What the labels of one roll share."""
    return {"ink_bias": rng.uniform(-0.1, 0.15), "light_angle": rng.uniform(0, 6.28), "table": rng.uniform(70, 130)}


def make_one(record: dict, fault: str | None, odd: str | None, rng: random.Random, roll: dict) -> np.ndarray:
    return photograph(_printed(record, fault, rng), rng, roll, odd)


def make_roll(record: dict, name: str, seed: int, faults: list[str], odd: list[str], size: int, out: Path) -> None:
    """Writes the photos of one roll and, apart from them, the right answers."""
    rng = random.Random(seed)
    roll = roll_settings(rng)
    (out / "photos").mkdir(parents=True, exist_ok=True)
    (out / "answers").mkdir(parents=True, exist_ok=True)
    answers = {}
    for number, (fault, kind) in enumerate(roll_plan(rng, faults, odd, size), 1):
        label = f"{name}-{number:02d}"
        photo = make_one(record, fault, kind, rng, roll)
        cv2.imwrite(str(out / "photos" / f"{label}.jpg"), photo, [cv2.IMWRITE_JPEG_QUALITY, 82])
        answers[label] = {"bad": fault is not None, "kind": fault or kind or "plain"}
    (out / "answers" / f"{name}.json").write_text(json.dumps(answers, indent=1, sort_keys=True) + "\n")
