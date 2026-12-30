"""Minimum detectable effect sizes for three school-trial designs (Dong and Maynard 2013, half treated)."""

from math import exp, lgamma, log, sqrt

DESIGNS = (
    ("schools", "Assign whole schools"),
    ("classrooms", "Assign classrooms inside each school"),
    ("students", "Assign students inside each classroom"),
)

# name: (default, low, high, whole number)
FIELDS = {
    "schools": (40, 4, 1000, True),
    "classrooms": (4, 2, 40, True),
    "students": (22, 5, 100, True),
    "icc_school": (0.15, 0, 0.6, False),
    "icc_class": (0.08, 0, 0.6, False),
    "r2_school": (0.6, 0, 0.95, False),
    "r2_class": (0.4, 0, 0.95, False),
    "r2_student": (0.4, 0, 0.95, False),
    "effect_spread": (0.25, 0, 2, False),
    "attrition": (0.1, 0, 0.6, False),
    "takeup": (0.75, 0.05, 1, False),
    "spill_schools": (0.02, 0, 0.9, False),
    "spill_classrooms": (0.1, 0, 0.9, False),
    "spill_students": (0.25, 0, 0.9, False),
    "subgroup": (0.15, 0.02, 1, False),
    "versions": (2, 1, 8, True),
    "target": (0.2, 0.02, 1.5, False),
}
MAX_SCHOOLS = 5000


class Invalid(ValueError):
    def __init__(self, field, message):
        super().__init__(message)
        self.field = field


def parse(raw):
    if not isinstance(raw, dict):
        raise Invalid("body", "Send the settings as one JSON object.")
    out = {}
    for name, (default, low, high, whole) in FIELDS.items():
        value = raw.get(name, default)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
            raise Invalid(name, f"{name} must be a number from {low} to {high}.")
        if whole and value != int(value):
            raise Invalid(name, f"{name} must be a whole number.")
        out[name] = int(value) if whole else float(value)
    if out["icc_school"] + out["icc_class"] >= 0.9:
        raise Invalid("icc_class", "icc_school and icc_class together must stay under 0.9.")
    for design, _ in DESIGNS:
        if out["takeup"] <= out[f"spill_{design}"]:
            raise Invalid(f"spill_{design}", f"spill_{design} must be lower than takeup.")
    return out


def _beta_fraction(a, b, x):
    tiny = 1e-300
    first = 1 - (a + b) * x / (a + 1)
    c, d = 1.0, 1 / (first if abs(first) > tiny else tiny)
    h = d
    for m in range(1, 300):
        for num in (
            m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
            -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1)),
        ):
            d = 1 + num * d
            d = 1 / (d if abs(d) > tiny else tiny)
            c = 1 + num / c
            c = c if abs(c) > tiny else tiny
            h *= d * c
        if abs(d * c - 1) < 1e-12:
            break
    return h


def _beta(a, b, x):
    if x <= 0 or x >= 1:
        return min(max(x, 0.0), 1.0)
    front = exp(lgamma(a + b) - lgamma(a) - lgamma(b) + a * log(x) + b * log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * _beta_fraction(a, b, x) / a
    return 1 - front * _beta_fraction(b, a, 1 - x) / b


def t_quantile(p, df):
    """Upper quantile of Student's t, p above 0.5."""
    low, high = 0.0, 1000.0
    for _ in range(80):
        mid = (low + high) / 2
        if 1 - _beta(df / 2, 0.5, df / (df + mid * mid)) / 2 < p:
            low = mid
        else:
            high = mid
    return mid


def mdes(design, s, schools=None, share=1.0):
    """Effect in student standard deviations found with 80% power, two-sided 0.05; None if it cannot be estimated."""
    k = s["schools"] if schools is None else schools
    j = s["classrooms"]
    n = s["students"] * (1 - s["attrition"]) * share
    rho3, rho2 = s["icc_school"], s["icc_class"]
    rho1 = 1 - rho3 - rho2
    split = 0.25
    student = rho1 * (1 - s["r2_student"]) / (split * k * j * n)
    if design == "schools":
        df = k - 2 - (1 if s["r2_school"] else 0)
        if df < 1:
            return None
        var = rho3 * (1 - s["r2_school"]) / (split * k) + rho2 * (1 - s["r2_class"]) / (split * k * j) + student
    else:
        df = k - 1
        if df < 1:
            return None
        var = rho3 * s["effect_spread"] / k + student
        if design == "classrooms":
            var += rho2 * (1 - s["r2_class"]) / (split * k * j)
        else:
            var += rho2 * s["effect_spread"] / (k * j)
    return (t_quantile(0.975, df) + t_quantile(0.8, df)) * sqrt(var)


def schools_needed(design, s, effect):
    def enough(k):
        found = mdes(design, s, schools=k)
        return found is not None and found <= effect

    if not enough(MAX_SCHOOLS):
        return None
    low, high = 2, MAX_SCHOOLS
    while low < high:
        mid = (low + high) // 2
        low, high = (low, mid) if enough(mid) else (mid + 1, high)
    return low


def plan(raw):
    s = parse(raw)
    rows = []
    for design, label in DESIGNS:
        gap = s["takeup"] - s[f"spill_{design}"]
        whole = mdes(design, s)
        per_version = mdes(design, s, schools=s["schools"] // s["versions"])
        rows.append(
            {
                "design": design,
                "label": label,
                "mdes": whole,
                "use_gap": gap,
                "effect_per_user": None if whole is None else whole / gap,
                "schools_needed": schools_needed(design, s, s["target"] * gap),
                "mdes_subgroup": mdes(design, s, share=s["subgroup"]),
                "mdes_per_version": per_version,
            }
        )
    able = [r for r in rows if r["schools_needed"] is not None]
    best = min(able, key=lambda r: r["schools_needed"])["design"] if able else None
    return {"settings": s, "rows": rows, "fewest_schools": best}
