"""sRGB, CIELAB (D65) and the CIEDE2000 color difference."""

from math import atan2, cos, degrees, exp, hypot, radians, sin, sqrt

WHITE = (0.95047, 1.0, 1.08883)
TO_XYZ = ((0.4124564, 0.3575761, 0.1804375), (0.2126729, 0.7151522, 0.0721750), (0.0193339, 0.1191920, 0.9503041))


def to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def to_srgb(c: float) -> float:
    c = min(1.0, max(0.0, c))
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def hex_linear(value: str) -> tuple[float, ...]:
    return tuple(to_linear(int(value[i : i + 2], 16) / 255) for i in (1, 3, 5))


def linear_hex(rgb) -> str:
    return "#" + "".join(f"{round(to_srgb(float(c)) * 255):02x}" for c in rgb)


def lab_of_linear(rgb) -> tuple[float, float, float]:
    def f(t: float) -> float:
        return t ** (1 / 3) if t > (6 / 29) ** 3 else t / (3 * (6 / 29) ** 2) + 4 / 29

    x, y, z = (f(sum(m * float(c) for m, c in zip(row, rgb)) / w) for row, w in zip(TO_XYZ, WHITE))
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def lab_of_hex(value: str) -> tuple[float, float, float]:
    return lab_of_linear(hex_linear(value))


def ciede2000(lab1, lab2, kl: float = 1.0) -> float:
    """CIEDE2000 as Sharma, Wu and Dalal write it out. A larger kl counts lightness less."""
    (l1, a1, b1), (l2, a2, b2) = lab1, lab2
    c_bar = (hypot(a1, b1) + hypot(a2, b2)) / 2
    g = 0.5 * (1 - sqrt(c_bar**7 / (c_bar**7 + 25**7)))
    a1, a2 = (1 + g) * a1, (1 + g) * a2
    c1, c2 = hypot(a1, b1), hypot(a2, b2)
    h1 = degrees(atan2(b1, a1)) % 360 if c1 else 0.0
    h2 = degrees(atan2(b2, a2)) % 360 if c2 else 0.0
    dh = 0.0
    if c1 * c2:
        dh = h2 - h1
        if dh > 180:
            dh -= 360
        elif dh < -180:
            dh += 360
    d_l, d_c = l2 - l1, c2 - c1
    d_h = 2 * sqrt(c1 * c2) * sin(radians(dh / 2))
    l_bar, c_bar = (l1 + l2) / 2, (c1 + c2) / 2
    h_bar = h1 + h2
    if c1 * c2:
        if abs(h1 - h2) > 180:
            h_bar += 360 if h_bar < 360 else -360
        h_bar /= 2
    t = (1 - 0.17 * cos(radians(h_bar - 30)) + 0.24 * cos(radians(2 * h_bar)) + 0.32 * cos(radians(3 * h_bar + 6))
         - 0.20 * cos(radians(4 * h_bar - 63)))
    s_l = 1 + 0.015 * (l_bar - 50) ** 2 / sqrt(20 + (l_bar - 50) ** 2)
    s_c = 1 + 0.045 * c_bar
    s_h = 1 + 0.015 * c_bar * t
    r_t = (-sin(radians(60 * exp(-(((h_bar - 275) / 25) ** 2))))) * 2 * sqrt(c_bar**7 / (c_bar**7 + 25**7))
    x, y, z = d_l / (kl * s_l), d_c / s_c, d_h / s_h
    return sqrt(x * x + y * y + z * z + r_t * y * z)
