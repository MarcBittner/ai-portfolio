"""Everything here is made up."""

DISTRICTS = (
    "Riverbend", "Cedar Hollow", "Maple Fork", "Stone Harbor", "Prairie View", "Fox Ridge",
    "Willow Creek", "Lantern Hill", "Bluewater", "Orchard Flats", "Granite Pass", "Juniper Valley",
)
NUMBERS = range(1, len(DISTRICTS) + 1)
BIG = 1
SCHOOLS = ("North Elementary", "Central Middle", "East Primary", "West Academy")
FIRST = ("Ada", "Ben", "Cleo", "Dev", "Elin", "Finn", "Gia", "Hugo", "Isla", "Jude", "Kira", "Lev", "Mina", "Nico")
LAST = ("Alder", "Brook", "Crane", "Dale", "Ember", "Frost", "Grove", "Heath", "Ivy", "Lake", "Moss", "Reed")


def district(number):
    return DISTRICTS[number - 1]
