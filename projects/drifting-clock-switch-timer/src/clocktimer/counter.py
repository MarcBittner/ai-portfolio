"""Counts what came out, from the pictures alone.

It reads the number burned into each picture at the source. It is told only the first and last
number the source sent while the pictures were recorded. It knows nothing of how they were chosen.
"""

from . import picture


def read_number(frame: bytes) -> int:
    luma = picture.luma(frame)
    text = ""
    for place in range(picture.DIGITS):
        seen = "".join(
            "1"
            if luma[(picture.TOP + (i // 3) * picture.CELL) * picture.WIDTH
                    + picture.LEFT + place * 4 * picture.CELL + (i % 3) * picture.CELL] > 128
            else "0"
            for i in range(15)
        )
        text += next(d for d, shape in picture.FONT.items() if shape == seen)
    return int(text)


def count(shown: list[bytes], first_sent: int, last_sent: int) -> dict:
    """`shown` is every new picture handed to the screen, in order.

    A first picture older than `first_sent` is the one the screen was already holding.
    """
    numbers = [read_number(f) for f in shown]
    low = first_sent
    if numbers and numbers[0] < first_sent:
        low = numbers.pop(0) + 1
    inside = [n for n in numbers if low <= n <= last_sent]
    went_in, came_out = last_sent - low + 1, len(set(inside))
    return {
        "went_in": went_in,
        "came_out": came_out,
        "missing": went_in - came_out,
        "twice": len(inside) - came_out,
    }
