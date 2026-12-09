"""The rate book. Every number a quote can use lives here, under a rule id and one version."""
from decimal import Decimal as D

VERSION = "2027.1"

PLANS = {
    "bronze": {"name": "Bronze HSA", "base": D("300.00"), "deductible": D("6000"), "coinsurance": D("0.40"), "oop_max": D("8000"), "copays": {}},
    "silver": {"name": "Silver PPO", "base": D("380.00"), "deductible": D("3000"), "coinsurance": D("0.30"), "oop_max": D("7000"),
               "copays": {"primary": D("35"), "specialist": D("70")}},
    "gold": {"name": "Gold PPO", "base": D("460.00"), "deductible": D("1000"), "coinsurance": D("0.20"), "oop_max": D("5000"),
             "copays": {"primary": D("20"), "specialist": D("45")}},
}

# (youngest age, oldest age, factor)
AGE_BANDS = [(0, 20, D("0.765")), (21, 24, D("1.000")), (25, 29, D("1.080")), (30, 34, D("1.180")), (35, 39, D("1.250")),
             (40, 44, D("1.320")), (45, 49, D("1.500")), (50, 54, D("1.850")), (55, 59, D("2.300")), (60, 99, D("2.800"))]

AREAS = {"100": ("New York metro", D("1.15")), "606": ("Chicago", D("1.05")), "787": ("Austin", D("0.95")), "850": ("Phoenix", D("0.92"))}

# (fewest enrolled employees, most, factor)
GROUP_SIZE = [(2, 9, D("1.06")), (10, 24, D("1.02")), (25, 50, D("1.00"))]

CHARGED_CHILDREN = 3
CHILD_AGE_LIMIT = 26
MIN_PARTICIPATION = D("0.70")

SERVICES = {
    "primary": ("Primary care visit", D("160")),
    "specialist": ("Specialist visit", D("280")),
    "mri": ("MRI scan", D("1200")),
    "er": ("Emergency room visit", D("2400")),
}
