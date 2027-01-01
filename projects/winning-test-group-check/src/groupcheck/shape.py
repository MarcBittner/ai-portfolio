"""The shape every test here has: four ways of cutting the same users, twelve groups."""

from itertools import product

DIMENSIONS = {
    "phone": {"iphone": "iPhone", "android": "Android", "tablet": "Tablet"},
    "language": {"en": "English", "es": "Spanish", "de": "German", "fr": "French"},
    "source": {"advert": "Came by advert", "friend": "Came by a friend", "search": "Came by search"},
    "app_age": {"current": "Current app version", "older": "Older app version"},
}
NAMES = list(DIMENSIONS)
CELLS = list(product(*(DIMENSIONS[d] for d in NAMES)))
GROUPS = [(d, value) for d in NAMES for value in DIMENSIONS[d]]

USERS = 400_000
DAYS = 28


def label(group):
    return DIMENSIONS[group[0]][group[1]]


def members(group):
    """Indexes of the cells whose users belong to the group."""
    position = NAMES.index(group[0])
    return [i for i, cell in enumerate(CELLS) if cell[position] == group[1]]
