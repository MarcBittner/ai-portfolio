"""The studio source: a ball crossing a plain field, with the picture's running number burned in.

Frames are 8 bit YCbCr 4:2:2 in the byte order Cb Y Cr Y.
"""

WIDTH, HEIGHT = 96, 54
LINE = WIDTH * 2
DIGITS = 6
CELL = 2  # screen pixels per font pixel
LEFT, TOP = 4, 4
FONT = {
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111",
    "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001001001001",
    "8": "111101111101111", "9": "111101111001111",
}
INK, PAPER = 235, 16


def _blank() -> bytes:
    frame = bytearray(bytes((110, 90, 110, 90)) * (WIDTH * HEIGHT // 2))
    for y in range(16, HEIGHT):  # a plain field with a centre line
        frame[y * LINE + WIDTH + 1] = 180
    for y in range(HEIGHT):
        if y < 16:
            frame[y * LINE : (y + 1) * LINE] = bytes((128, PAPER)) * WIDTH
    return bytes(frame)


BLANK = _blank()


def _box(frame: bytearray, x: int, y: int, w: int, h: int, luma: int) -> None:
    for row in range(y, y + h):
        start = row * LINE + x * 2
        frame[start : start + w * 2] = bytes((128, luma)) * w


def render(number: int) -> bytes:
    frame = bytearray(BLANK)
    for place, digit in enumerate(f"{number % 10**DIGITS:0{DIGITS}d}"):
        for i, bit in enumerate(FONT[digit]):
            if bit == "1":
                x = LEFT + place * 4 * CELL + (i % 3) * CELL
                _box(frame, x, TOP + (i // 3) * CELL, CELL, CELL, INK)
    span = WIDTH - 8
    step = number % (2 * span)
    _box(frame, step if step < span else 2 * span - step, 32, 8, 8, INK)
    return bytes(frame)


def luma(frame: bytes) -> bytes:
    return frame[1::2]
