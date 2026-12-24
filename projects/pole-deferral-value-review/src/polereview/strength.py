"""Screening check of one wood pole: bending at the ground line against the strength left there."""
from collections.abc import Callable
from dataclasses import dataclass, replace
from math import pi, radians, sin, sqrt

from . import rules

MPH_FACTOR = 0.00256
STRENGTH_FACTOR = 0.000264
ICE_WEIGHT = 1.244

# +1: more of it makes the pole safer. -1: more of it makes the pole weaker.
INPUTS = {"circ": 1, "shell": 1, "span": -1, "angle": -1, "tension": -1, "cable": -1}

Ranges = dict[str, tuple[float, float]]


@dataclass(slots=True)
class Pole:
    pole_id: str
    species: str
    length_ft: float
    pole_class: str
    grade: str
    elevation_ft: float
    conductor_count: int
    conductor_diameter_in: float
    conductor_height_ft: float
    conductor_weight_lb_ft: float = 0
    conductor_offset_ft: float = 0
    cable_count: int = 0
    cable_height_ft: float = 0
    cable_tension_lb: float = 0
    equipment: str = ""
    equipment_weight_lb: float = 0
    equipment_offset_ft: float = 0
    equipment_height_ft: float = 0
    equipment_area_sqft: float = 0
    equipment_face: str = "round"

    @property
    def height_ft(self) -> float:
        return self.length_ft - (0.1 * self.length_ft + 2)


@dataclass(slots=True)
class Inputs:
    circ: float
    shell: float
    span: float
    angle: float
    tension: float
    cable: float


@dataclass(slots=True)
class Load:
    name: str
    height_ft: float
    wind_lb: float
    wind_moment: float
    steady_moment: float

    @property
    def moment(self) -> float:
        return self.wind_moment + self.steady_moment


def loading(elevation_ft: float) -> rules.Loading:
    return rules.HEAVY if elevation_ft > rules.HEAVY_ABOVE_FT else rules.LIGHT


def limit(grade: str) -> float:
    return max(1.0, rules.NEW_FACTOR[grade] * rules.REMAINING_SHARE[grade])


def mph(psf: float) -> float:
    return sqrt(psf / MPH_FACTOR)


def loads(p: Pole, x: Inputs, wind_mph: float | None = None) -> list[Load]:
    rule = loading(p.elevation_ft)
    share = 1.0 if wind_mph is None else MPH_FACTOR * wind_mph**2 / rule.round_psf
    round_psf, flat_psf, ice = rule.round_psf * share, rule.flat_psf * share, rule.ice_in
    pull = 2 * sin(radians(x.angle) / 2)

    h = p.height_ft
    ground, top = x.circ / pi, rules.TOP_CIRC_IN[p.pole_class] / pi
    out = [Load("Pole", h * (ground + 2 * top) / (3 * (ground + top)), round_psf * h * (ground + top) / 24,
                round_psf * h * h * (ground + 2 * top) / 72, 0)]

    n, d = p.conductor_count, p.conductor_diameter_in
    force = round_psf * (d + 2 * ice) / 12 * x.span * n
    weight = p.conductor_weight_lb_ft + ICE_WEIGHT * ice * (d + ice)
    out.append(Load("Conductors", p.conductor_height_ft, force, force * p.conductor_height_ft,
                    pull * x.tension * n * p.conductor_height_ft + weight * x.span * n * p.conductor_offset_ft))
    if p.cable_count:
        force = round_psf * (x.cable + 2 * ice) / 12 * x.span * p.cable_count
        out.append(Load("Cables of others", p.cable_height_ft, force, force * p.cable_height_ft,
                        pull * p.cable_tension_lb * p.cable_count * p.cable_height_ft))
    if p.equipment:
        force = (flat_psf if p.equipment_face == "flat" else round_psf) * p.equipment_area_sqft
        out.append(Load(p.equipment.capitalize(), p.equipment_height_ft, force, force * p.equipment_height_ft,
                        p.equipment_weight_lb * p.equipment_offset_ft))
    return out


def strength(p: Pole, x: Inputs) -> float:
    core = max(0.0, x.circ - 2 * pi * x.shell)
    return STRENGTH_FACTOR * rules.FIBRE_PSI[p.species] * (x.circ**3 - core**4 / x.circ)


def factor(p: Pole, x: Inputs, wind_mph: float | None = None) -> float:
    return strength(p, x) / sum(load.moment for load in loads(p, x, wind_mph))


def _corner(p: Pole, ranges: Ranges, best: bool) -> Inputs:
    return Inputs(*(ranges[n][1] if (sign > 0) == best else ranges[n][0] for n, sign in INPUTS.items()))


def corners(p: Pole, ranges: Ranges) -> tuple[float, float]:
    """Lowest and highest factor. Each input moves the factor one way only, so two corners are enough."""
    return factor(p, _corner(p, ranges, False)), factor(p, _corner(p, ranges, True))


def decide(low: float, high: float, at_least: float) -> str:
    if low >= at_least:
        return "keep"
    return "replace" if high < at_least else "measure"


def _bisect(passes: Callable[[float], bool], good: float, bad: float) -> float | None:
    if not passes(good) or passes(bad):
        return None
    for _ in range(45):
        middle = (good + bad) / 2
        if passes(middle):
            good = middle
        else:
            bad = middle
    return good


def break_even(p: Pole, ranges: Ranges, name: str) -> tuple[float | None, float | None]:
    """Values of one input that settle the pole: (safe side means keep, weak side means replace).

    The two are equal when nothing else is in doubt. None means that measuring this input alone cannot give that answer.
    """
    at_least = limit(p.grade)
    low, high = ranges[name]
    good, bad = (high, low) if INPUTS[name] > 0 else (low, high)
    worst, best = _corner(p, ranges, False), _corner(p, ranges, True)
    keep_at = _bisect(lambda v: factor(p, replace(worst, **{name: v})) >= at_least, good, bad)
    replace_at = _bisect(lambda v: factor(p, replace(best, **{name: v})) >= at_least, good, bad)
    return keep_at, replace_at


def wind_at_limit(p: Pole, x: Inputs) -> float | None:
    """Wind speed at which the factor equals the limit. None if the steady loads alone are already too much."""
    parts = loads(p, x)
    spare = strength(p, x) / limit(p.grade) - sum(load.steady_moment for load in parts)
    if spare <= 0:
        return None
    share = spare / sum(load.wind_moment for load in parts)
    return mph(loading(p.elevation_ft).round_psf * share)
