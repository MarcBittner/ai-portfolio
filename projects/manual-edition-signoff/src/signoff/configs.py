"""What a build is made of, and the builds the registry starts with."""

REPAIRS = {
    "sections": ("Split the manual by section for search, not by length", {"chunking": "section"}),
    "warnings": ("Keep warnings attached to their procedure", {"attach": True}),
    "restore": ("Restore the dropped warning in the manual", {"edition": "ed4r"}),
}

HISTORY = [
    {"edition": "ed3", "chunking": "length", "size": 500, "top_k": 1, "attach": False},
    {"edition": "ed3", "chunking": "length", "size": 700, "top_k": 2, "attach": False},
    {"edition": "ed3", "chunking": "length", "size": 700, "top_k": 3, "attach": False},
]

# The new edition, built with the serving version's settings.
NEW_EDITION = {**HISTORY[-1], "edition": "ed4"}


def with_repairs(repairs):
    config = dict(NEW_EDITION)
    for name in REPAIRS:
        if name in repairs:
            config.update(REPAIRS[name][1])
    return config


def all_configs():
    names = list(REPAIRS)
    subsets = [[n for i, n in enumerate(names) if mask >> i & 1] for mask in range(2 ** len(names))]
    return [*HISTORY, *(with_repairs(s) for s in subsets)]
