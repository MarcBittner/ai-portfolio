"""Measures a picture. The recorded reading only says where to look; every number comes from the pixels."""

import io
import re

import numpy as np
from PIL import Image

from .color import ciede2000, lab_of_linear, linear_hex

WALL_ALBEDO = 0.80  # the room wall is a neutral white in every recipe
MIN_SIDE = 8  # pixels
TABLE = np.array([c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in np.arange(256) / 255])
LUMA = np.array([0.2126, 0.7152, 0.0722])
LABELS = ("algorithmicMedia", "trainedAlgorithmicMedia", "compositeWithTrainedAlgorithmicMedia", "digitalCapture")


def file_label(data: bytes) -> str | None:
    """The IPTC digital source type in the file's XMP, or None."""
    found = re.search(rb'DigitalSourceType(?:="|>)http://cv\.iptc\.org/newscodes/digitalsourcetype/(\w+)', data)
    return found.group(1).decode() if found and found.group(1).decode() in LABELS else None


def crop(image: np.ndarray, box, inner: bool = False) -> np.ndarray | None:
    """Pixels of a box given as fractions. None when it leaves the picture or is too small."""
    left, top, right, bottom = box
    if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
        return None
    if inner:  # a tapered leg fills the middle of its box, not the corners
        w, h = right - left, bottom - top
        left, right, top, bottom = left + 0.36 * w, right - 0.36 * w, top + 0.2 * h, bottom - 0.25 * h
    height, width = image.shape[:2]
    part = image[round(top * height) : round(bottom * height), round(left * width) : round(right * width)]
    floor = 3 if inner else MIN_SIDE
    return part.reshape(-1, 3) if part.shape[0] >= floor and part.shape[1] >= floor else None


def median(part: np.ndarray) -> np.ndarray:
    return np.median(TABLE[part], axis=0)


def patches(image, boxes, inner=False) -> list[np.ndarray]:
    parts = (crop(image, box, inner) for box in boxes)
    return [median(part) for part in parts if part is not None]


def measure(data: bytes, reading: dict) -> dict:
    image = np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))
    wall = patches(image, reading.get("wall", []))
    fabric = patches(image, reading.get("fabric", []))
    boxes = sorted(reading.get("legs", []), key=lambda b: (b[2] - b[0]) * (b[3] - b[1]), reverse=True)[:2]
    legs = patches(image, boxes, inner=True)
    out = {"size": image.shape[1::-1], "wall_disagrees": None, "light": None, "fabric": None, "legs": None,
           "fabric_spread": 0.0, "fabric_in_file": None}
    if len(wall) >= 2:
        # the color of the light on each patch, brightness taken out
        tints = [np.array([p[0] / p[1], p[2] / p[1]]) for p in wall]
        out["wall_disagrees"] = float(max(np.abs(a - b).max() for a in tints for b in tints))
        out["light"] = np.median(wall, axis=0)
    if len(fabric) >= 2:
        labs = [lab_of_linear(p) for p in fabric]
        out["fabric"] = np.median(fabric, axis=0)
        out["fabric_spread"] = max(ciede2000(a, b, kl=2) for a in labs for b in labs)
        out["fabric_in_file"] = linear_hex(out["fabric"])
    if legs:
        out["legs"] = np.mean(legs, axis=0)
    return out


def without_light(raw: np.ndarray, light: np.ndarray, fabric: np.ndarray | None, fabric_y: float) -> np.ndarray:
    """What the surface would show under white light: divided by the wall, in linear light.

    No sofa fabric is brighter than a white wall in the same light. Where the division says it is, the visible
    wall stands in shadow, so it gives the light's color only and the brightness is set from the sheet's fabric.
    """
    value = raw / np.maximum(light, 1e-4) * WALL_ALBEDO
    if fabric is not None:
        y = float(LUMA @ (fabric / np.maximum(light, 1e-4) * WALL_ALBEDO))
        if y > WALL_ALBEDO:
            value = value * (fabric_y / y)
    return np.clip(value, 0, 1)
