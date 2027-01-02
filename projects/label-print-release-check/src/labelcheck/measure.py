"""The checker: finds the label in a photo, straightens it and measures it against the approved one.

It knows the photo and the lot record, and nothing about how the photo was made.
"""

from pathlib import Path

import cv2
import numpy as np
import zxingcpp
from numpy.lib.stride_tricks import sliding_window_view

from . import artwork
from .artwork import HEIGHT, WIDTH

DIGITS = "0123456789"
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
MARKS = "-."
MODULES = 22
TOLERANCE = 0.2


def _orb(image: np.ndarray):
    return cv2.ORB_create(nfeatures=2500, fastThreshold=10).detectAndCompute(image, None)


class Approved:
    """The approved label for one lot record, prepared once."""

    def __init__(self, record: dict):
        self.record = record
        self.image = np.asarray(artwork.render(record))
        self.smooth = cv2.GaussianBlur(self.image, (0, 0), 1.0)
        self.keys = _orb(self.smooth)
        paper, ink = artwork.PAPER, artwork.INK
        self.darkness = np.clip((paper - self.smooth.astype(np.float32)) / (paper - ink), 0, 1)
        self.ink = (self.image < 128).astype(np.uint8)
        # The darkest and lightest the approved label is within one pixel of each place.
        self.high = cv2.dilate(self.darkness, np.ones((3, 3), np.uint8))
        self.low = cv2.erode(self.darkness, np.ones((3, 3), np.uint8))
        self.cells = artwork.cells(record)
        self.glyphs: dict[tuple, np.ndarray] = {}

    def weights(self, char: str, size: int) -> np.ndarray:
        """The character as printed thin, as approved and printed heavy."""
        if (char, size, "weights") not in self.glyphs:
            mask = np.asarray(artwork.glyph(char, size), np.float32) / 255
            kernel = np.ones((2, 2), np.uint8)
            shapes = (cv2.erode(mask, kernel), mask, cv2.dilate(mask, kernel))
            self.glyphs[char, size, "weights"] = np.stack([cv2.GaussianBlur(m, (0, 0), 1.0) for m in shapes])
        return self.glyphs[char, size, "weights"]

    def glyph(self, char: str, size: int) -> np.ndarray:
        if (char, size) not in self.glyphs:
            mask = np.asarray(artwork.glyph(char, size), np.float32) / 255
            self.glyphs[char, size] = cv2.GaussianBlur(mask, (0, 0), 1.0)
        return self.glyphs[char, size]


_approved: dict[tuple, Approved] = {}


def approved_for(record: dict) -> Approved:
    key = tuple(sorted(record.items()))
    if key not in _approved:
        _approved[key] = Approved(record)
    return _approved[key]


def _refine(photo: np.ndarray, approved: Approved, to_photo: np.ndarray) -> tuple[np.ndarray, float] | None:
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 60, 1e-6)
    try:
        fit, refined = cv2.findTransformECC(
            approved.smooth.astype(np.float32), photo.astype(np.float32),
            (to_photo / to_photo[2, 2]).astype(np.float32), cv2.MOTION_HOMOGRAPHY, criteria, None, 3,
        )
    except cv2.error:
        return None
    return refined, float(fit)


def straighten(photo: np.ndarray, approved: Approved) -> tuple[np.ndarray, float] | None:
    """ORB points with a RANSAC homography, then refined by the ECC method. None when it fails.

    Printed text repeats itself, so a strict and a lenient choice of point pairs are both tried
    and the one that fits best is kept.
    """
    keys, descriptors = _orb(photo)
    if descriptors is None or len(keys) < 30:
        return None
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(approved.keys[1], descriptors, k=2)
    best = None
    for ratio in (0.85, 0.75, 0.95):
        good = [p[0] for p in pairs if len(p) == 2 and p[0].distance < ratio * p[1].distance]
        if len(good) < 20:
            continue
        on_label = np.float32([approved.keys[0][m.queryIdx].pt for m in good])
        on_photo = np.float32([keys[m.trainIdx].pt for m in good])
        to_photo, inliers = cv2.findHomography(on_label, on_photo, cv2.RANSAC, 2.5)
        if to_photo is None or inliers.sum() < 15:
            continue
        found = _refine(photo, approved, to_photo)
        if found and (best is None or found[1] > best[1]):
            best = found
        if best and best[1] > 0.96:
            break
    return best


def _even(flat: np.ndarray) -> np.ndarray:
    """Ink as 1 and paper as 0, whatever the light did across the label."""
    grey = flat.astype(np.float32)
    paper = cv2.morphologyEx(cv2.medianBlur(flat, 3), cv2.MORPH_CLOSE, np.ones((35, 35), np.uint8))
    paper = cv2.GaussianBlur(paper.astype(np.float32), (0, 0), 12)
    ratio = grey / np.maximum(paper, 1)
    ink = float(np.percentile(ratio[20:-20, 20:-20], 2))
    return np.clip((1 - ratio) / max(1 - ink, 0.2), 0, 1.2)


def _box(to_photo: np.ndarray, x: int, y: int, w: int, h: int, shape: tuple) -> list[float]:
    """A place on the label as fractions of the photo: left, top, width, height."""
    corners = np.float32([[[x, y], [x + w, y], [x + w, y + h], [x, y + h]]])
    moved = cv2.perspectiveTransform(corners, to_photo)[0]
    low, high = moved.min(axis=0), moved.max(axis=0)
    height, width = shape
    return [round(float(v), 4) for v in (low[0] / width, low[1] / height, (high[0] - low[0]) / width,
                                         (high[1] - low[1]) / height)]


def _field_rect(cells: list[artwork.Cell]) -> tuple[int, int, int, int]:
    x, y = min(c.x for c in cells), min(c.y for c in cells)
    return x, y, max(c.x + c.w for c in cells) - x, max(c.y + c.h for c in cells) - y


def _local_shift(dark: np.ndarray, approved: np.ndarray, rect: tuple, reach: int = 4) -> tuple[int, int]:
    x, y, w, h = rect
    template = approved[y : y + h, x : x + w]
    window = dark[y - reach : y + h + reach, x - reach : x + w + reach].astype(np.float32)
    found = cv2.matchTemplate(window, template, cv2.TM_SQDIFF)
    _, _, best, _ = cv2.minMaxLoc(found)
    return best[0] - reach, best[1] - reach


def _patches(wrong: np.ndarray) -> float:
    """Pixels that are wrong together with their neighbours."""
    return float(cv2.morphologyEx(wrong.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).sum())


def _candidates(char: str) -> str:
    if char.isdigit():
        return DIGITS + " "
    if char.isalpha() and char.isascii():
        return LETTERS + " "
    if char in MARKS:
        return char + " "
    return " "


def _cell(approved: Approved, dark: np.ndarray, soft: np.ndarray, cell: artwork.Cell, dx: int, dy: int):
    """Damage of one character's print, and the other character that would fit better, if any."""
    mask = approved.ink[cell.y : cell.y + cell.h, cell.x : cell.x + cell.w]
    floor = cell.size * cell.size * 0.08
    # The character may sit a pixel or two off its line, so take the best place near it.
    best = None
    for sx in range(dx - 2, dx + 3):
        for sy in range(dy - 2, dy + 3):
            seen = soft[cell.y + sy : cell.y + sy + cell.h, cell.x + sx : cell.x + sx + cell.w]
            off = float(np.abs(seen - approved.glyph(cell.char, cell.size)).sum())
            if best is None or off < best[0]:
                best = (off, sx, sy)
    off, sx, sy = best
    seen = dark[cell.y + sy : cell.y + sy + cell.h, cell.x + sx : cell.x + sx + cell.w]
    # A pixel of tolerance on each side: the normal spread of ink is not damage. What is left has
    # to hang together as a patch, because a ragged edge is not damage either.
    low = approved.low[cell.y : cell.y + cell.h, cell.x : cell.x + cell.w]
    high = approved.high[cell.y : cell.y + cell.h, cell.x : cell.x + cell.w]
    norm = max(float(mask.sum()), floor)
    missing = _patches(low - seen > TOLERANCE) / norm
    extra = _patches(seen - high > TOLERANCE) / norm
    wrong = None
    expected = approved.glyph(cell.char, cell.size)
    others = [o for o in _candidates(cell.char) if o != cell.char]
    if others:
        # Every place near by and three weights of ink, so that neither a print that sits off its
        # line nor one that ran heavy makes another character look like the better fit.
        window = soft[cell.y + dy - 2 : cell.y + dy + cell.h + 2, cell.x + dx - 2 : cell.x + dx + cell.w + 2]
        places = sliding_window_view(window, (cell.h, cell.w)).reshape(-1, 1, cell.h, cell.w)

        def closest(char: str) -> float:
            return float(((places - approved.weights(char, cell.size)[None]) ** 2).sum(axis=(2, 3)).min())

        as_expected = closest(cell.char)
        for other in others:
            apart = float(((approved.glyph(other, cell.size) - expected) ** 2).sum())
            if apart < 4:
                continue
            gain = (as_expected - closest(other)) / apart
            if wrong is None or gain > wrong[1]:
                wrong = (other, gain)
    return missing, extra, wrong


def _symbol(approved: Approved, dark: np.ndarray, record: dict) -> tuple[float, str, tuple]:
    """The share of wrong squares in the worst patch of the 2D code."""
    x, y, side, _ = artwork.SYMBOL_BOX
    step = side / MODULES
    shift = _local_shift(dark, approved.darkness, artwork.SYMBOL_BOX)
    seen = np.zeros((MODULES, MODULES), bool)
    want = np.zeros((MODULES, MODULES), bool)
    for row in range(MODULES):
        for column in range(MODULES):
            left, top = int(x + (column + 0.25) * step), int(y + (row + 0.25) * step)
            size = max(2, int(step / 2))
            want[row, column] = approved.ink[top : top + size, left : left + size].mean() > 0.5
            seen[row, column] = dark[top + shift[1] : top + shift[1] + size,
                                     left + shift[0] : left + shift[0] + size].mean() > 0.5
    wrong = (seen != want).astype(np.float32)
    patches = cv2.boxFilter(wrong, -1, (3, 4), normalize=True, borderType=cv2.BORDER_CONSTANT)
    row, column = np.unravel_index(int(patches.argmax()), patches.shape)
    share = float(patches[row, column])
    kind = "missing" if (want & ~seen).sum() >= (seen & ~want).sum() else "extra"
    rect = (int(x + (column - 1.5) * step), int(y + (row - 2) * step), int(3 * step), int(4 * step))
    return share, kind, rect


def _read_code(photo: np.ndarray) -> str | None:
    found = zxingcpp.read_barcodes(photo, formats=zxingcpp.BarcodeFormat.DataMatrix)
    return found[0].bytes.decode("latin-1") if found else None


def measure(photo: np.ndarray, record: dict) -> dict:
    approved = approved_for(record)
    out = {"straight": False, "fit": 0.0, "code": _read_code(photo), "glare": {}, "wrong": [], "boxes": {},
           "print": {"score": 0.0, "field": "symbol", "kind": "missing", "box": None}}
    found = straighten(photo, approved)
    if found is None:
        return out
    to_photo, fit = found
    flat = cv2.warpPerspective(photo, to_photo, (WIDTH, HEIGHT), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                               borderMode=cv2.BORDER_REPLICATE)
    out["straight"], out["fit"] = True, round(fit, 4)
    dark = _even(flat)
    soft = cv2.GaussianBlur(np.clip(dark, 0, 1), (0, 0), 0.6)
    worst = None
    wrong = []
    for field in dict.fromkeys(c.field for c in approved.cells):
        cells = [c for c in approved.cells if c.field == field]
        rect = _field_rect(cells)
        out["boxes"][field] = _box(to_photo, *rect, photo.shape)
        if field in ("device", "lot", "expiry", "storage"):
            part = flat[rect[1] : rect[1] + rect[3], rect[0] : rect[0] + rect[2]]
            out["glare"][field] = round(float((part >= 253).mean()), 4)
        dx, dy = _local_shift(dark, approved.darkness, rect)
        for cell in cells:
            missing, extra, other = _cell(approved, dark, soft, cell, dx, dy)
            score, kind = (missing, "missing") if missing >= extra else (extra, "extra")
            box = _box(to_photo, cell.x, cell.y, cell.w, cell.h, photo.shape)
            if worst is None or score > worst["score"]:
                worst = {"score": round(score, 4), "field": field, "index": cell.index, "kind": kind, "box": box}
            if other and other[1] > 0.2:
                wrong.append({"field": field, "index": cell.index, "expected": cell.char, "seen": other[0],
                              "gain": round(other[1], 4), "box": box})
    x, y, side, _ = artwork.SYMBOL_BOX
    out["boxes"]["symbol"] = _box(to_photo, x, y, side, side, photo.shape)
    out["glare"]["symbol"] = round(float((flat[y : y + side, x : x + side] >= 253).mean()), 4)
    share, kind, rect = _symbol(approved, dark, record)
    # A reader corrects a code's damage, so its squares are compared one by one as well.
    if share > worst["score"]:
        worst = {"score": round(share, 4), "field": "symbol", "kind": kind, "box": _box(to_photo, *rect, photo.shape)}
    out["print"] = worst
    out["wrong"] = sorted(wrong, key=lambda w: -w["gain"])[:6]
    return out


def measure_folder(folder: Path, record: dict, roll: int) -> list[dict]:
    rows = []
    for path in sorted(folder.glob(f"*{roll}-*.jpg")):
        photo = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
        rows.append({"id": path.stem, "roll": roll, **measure(photo, record)})
    return rows
