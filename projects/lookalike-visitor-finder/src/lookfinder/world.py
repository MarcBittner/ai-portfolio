"""Made-up visitors. Written before either method and frozen: its hash stands in every results file.

Pure standard library, one seed, so the same people come out on every run of the same Python version.
A visitor's hidden plan and stage give page views over 42 days. What is asked about happens on days 43 to 49
and is returned apart from the pages.
"""

import random

SEED = 20260101
DAYS = 42
SETS = (("train", 8000), ("choose", 1000), ("find", 4000), ("ask", 1000))

# Twelve things a visitor may do next. No health, children, faith, politics or money trouble:
# an audience firm must not build those lightly.
ACTIONS = (
    "buy a used car", "rent a flat", "book a trip", "change phone contract", "buy a laptop",
    "switch electricity supplier", "buy a bicycle", "refit a kitchen", "buy a sofa",
    "start a language course", "buy a washing machine", "buy a camera",
)

# Three "voices" per plan: the same plan read about on other sites in other words.
VOICES = (
    (("used car", "mileage"), ("second-hand motor", "odometer"), ("pre-owned estate", "service book")),
    (("flat to rent", "deposit"), ("rental apartment", "tenancy"), ("studio letting", "landlord terms")),
    (("city break", "flights"), ("holiday getaway", "airfare"), ("long weekend away", "train fares")),
    (("mobile tariff", "data allowance"), ("phone plan", "roaming"), ("SIM-only deal", "minutes bundle")),
    (("laptop", "battery life"), ("notebook computer", "processor"), ("ultrabook", "screen size")),
    (("electricity tariff", "unit rate"), ("power supplier", "standing charge"), ("green energy deal", "meter")),
    (("bicycle", "frame size"), ("road bike", "gears"), ("commuter cycle", "saddle")),
    (("kitchen refit", "worktops"), ("new cabinets", "splashback"), ("galley makeover", "fitters")),
    (("sofa", "fabric"), ("settee", "upholstery"), ("corner couch", "cushions")),
    (("language course", "grammar"), ("evening Spanish class", "vocabulary"), ("conversation lessons", "fluency")),
    (("washing machine", "spin speed"), ("washer", "drum size"), ("laundry appliance", "rinse cycle")),
    (("camera", "lens"), ("mirrorless body", "sensor"), ("compact shooter", "zoom")),
)
STAGES = {
    # research: early reading
    "research": ("{a}: which one to pick", "how to compare a {a}", "what {b} tells you", "{a} mistakes to avoid"),
    # choose: close to doing it
    "choose": ("{a} offers this week", "{a} prices compared", "{a} near you", "checking {b} before you say yes"),
    # paper: read before AND after, so only the order says which
    "paper": ("insurance for a {a}", "delivery and collection of a {a}", "paperwork for a {a}",
              "{a} guarantee terms"),
    # after: it is done
    "after": ("first week with a {a}", "looking after your {a}", "{b} problems and fixes", "review your {a}"),
}
# A rare hobby has a handful of pages of its own, and leads to one of the twelve things.
HOBBIES = (
    ("sailing knots", 2, ("tide tables for knot tyers", "the bowline in bad weather",
                          "harbour hostels for the knot meet", "ferry to the regatta", "berths for the meet week")),
    ("beekeeping", 0, ("reading a brood frame", "smoker fuel that lasts", "a van that takes six hives",
                       "load floor for hive boxes", "towing a honey trailer")),
    ("amateur radio", 4, ("building a dipole aerial", "morse by ear", "logging software for radio hams",
                          "ports a transceiver needs", "field day power and screens")),
    ("film photography", 11, ("developing black and white at home", "expired film tests",
                              "light meters that still work", "a digital body for old glass",
                              "adapter rings for old lenses")),
    ("cargo cycling", 6, ("loading a long-tail", "hub brakes on steep streets", "box bike for market stalls",
                          "cargo rack load limits", "locking a long frame")),
    ("calligraphy", 9, ("cutting a reed pen", "ink that does not feather", "reading old Arabic scripts",
                        "letterforms of the Cyrillic alphabet", "brush strokes in Japanese")),
)
NOISE_SUBJECTS = (
    "football", "tennis", "cricket", "weather", "soup", "bread", "pasta", "television", "crossword", "chess",
    "garden birds", "house plants", "street art", "jazz", "board games", "astronomy", "museum", "baking",
    "cinema", "crime novels", "quiz", "hiking boots", "coffee", "vinyl records",
)
NOISE_FORMS = ("{s} news today", "ten facts about {s}", "{s} for a rainy day", "the week in {s}",
               "readers ask about {s}", "a short history of {s}")

_PORTALS = (
    ("marketlane", "pennyroad", "brightaisle", "openstall", "townbazaar", "finchboard"),
    ("quillforum", "harbourpost", "elmgazette", "tallyguide", "moorfield", "lanternweekly"),
    ("cobblehelp", "ridgeanswers", "saltmarket", "kestreldigest", "plumline", "oakreview"),
)
_HOBBY_SITES = ("ropeclub", "hivenotes", "radioshack-fans", "silverprint", "longtail", "inkwell")
_NOISE_SITES = ("dailyrook", "sundialnews", "paperkite", "greenbench", "nightowl", "firstbus",
                "windowseat", "teatime", "cornershop", "bluebell",
                "ploughline", "gablenews", "otterpost", "mapleroom", "driftnet-weekly", "quietcorner")


def _catalog():
    rng = random.Random(SEED)
    pages, plan_pages, hobby_pages, noise_pages = [], {}, [], []

    def add(site, title):
        pages.append((site + ".example", title))
        return len(pages) - 1

    for plan, voices in enumerate(VOICES):
        for voice, (a, b) in enumerate(voices):
            for stage, forms in STAGES.items():
                plan_pages[plan, voice, stage] = [
                    add(rng.choice(_PORTALS[voice]), form.format(a=a, b=b)) for form in forms]
    for site, (_, _, titles) in zip(_HOBBY_SITES, HOBBIES):
        hobby_pages.append([add(site, t) for t in titles])
    for subject in NOISE_SUBJECTS:
        for form in NOISE_FORMS:
            noise_pages.append(add(rng.choice(_NOISE_SITES), form.format(s=subject)))
    return pages, plan_pages, hobby_pages, noise_pages


PAGES, PLAN_PAGES, HOBBY_PAGES, NOISE_PAGES = _catalog()


def _person(rng):
    """One person's views [(day, page)] over 42 days, and the set of things they do on days 43-49 (bits)."""
    views, did = [], 0
    hobby = rng.randrange(len(HOBBIES)) if rng.random() < 0.07 else None
    plan = rng.randrange(len(ACTIONS)) if rng.random() < 0.8 else None
    if hobby is not None and rng.random() < 0.75:
        plan = HOBBIES[hobby][1]
    favourite = rng.randrange(3)

    def read(count, first, last, stage_plan, stage):
        for _ in range(count):
            day = round(rng.uniform(first, last))
            if not 1 <= day <= DAYS:
                continue
            voice = favourite if rng.random() < 0.7 else rng.randrange(3)
            page = rng.choice(PLAN_PAGES[stage_plan, voice, stage])
            if hobby is not None and stage_plan == HOBBIES[hobby][1] and stage == "choose" and rng.random() < 0.8:
                page = rng.choice(HOBBY_PAGES[hobby][2:])
            views.append((day, page))

    plan_count = 0
    if plan is not None:
        size = rng.choice((0.35, 0.7, 1.0, 1.0, 1.6))
        length = rng.uniform(12, 28)
        state = rng.random()
        n = lambda low, high: max(1, round(rng.randint(low, high) * size))  # noqa: E731
        before = len(views)
        if state < 0.5:  # about to do it: days 43-49
            when = rng.uniform(43, 49)
            start = when - length
            read(n(4, 12), start, start + 0.6 * length, plan, "research")
            read(n(2, 6), start + 0.5 * length, when, plan, "paper")
            read(n(4, 12), start + 0.5 * length, when, plan, "choose")
            did |= 1 << plan
        elif state < 0.75:  # done already: the same paperwork, then after-care
            when = rng.uniform(10, 40)
            start = when - length
            read(n(4, 12), start, start + 0.6 * length, plan, "research")
            read(n(4, 10), start + 0.5 * length, when, plan, "choose")
            read(n(2, 6), when, min(DAYS, when + 10), plan, "paper")
            read(n(2, 8), when, min(DAYS, when + 18), plan, "after")
        else:  # still early, or gives up
            start = rng.uniform(8, 40)
            read(n(3, 12), start, start + 14, plan, "research")
            read(n(0, 2), start + 7, start + 16, plan, "choose")
        plan_count = len(views) - before
    if hobby is not None:
        for _ in range(rng.randint(3, 8)):
            views.append((rng.randint(1, DAYS), rng.choice(HOBBY_PAGES[hobby][:2])))
    for _ in range(max(3, round(plan_count * rng.uniform(0.25, 0.6)))):
        views.append((rng.randint(1, DAYS), rng.choice(NOISE_PAGES)))
    # A stray look at something else: no plan behind it.
    if rng.random() < 0.4:
        other, voice = rng.randrange(len(ACTIONS)), rng.randrange(3)
        day = rng.randint(1, DAYS)
        for _ in range(rng.randint(1, 4)):
            views.append((day, rng.choice(PLAN_PAGES[other, voice, rng.choice(("research", "choose"))])))
    if rng.random() < 0.04:  # reads very much of everything and looks like everybody
        for _ in range(rng.randint(100, 180)):
            if rng.random() < 0.5:
                views.append((rng.randint(1, DAYS), rng.choice(NOISE_PAGES)))
            else:
                key = (rng.randrange(len(ACTIONS)), rng.randrange(3), rng.choice(tuple(STAGES)))
                views.append((rng.randint(1, DAYS), rng.choice(PLAN_PAGES[key])))
    return views, did


def _ordered(rng, views):
    return [v for _, _, v in sorted((day, rng.random(), (day, page)) for day, page in views)]


def build():
    """{set name: [visitor]}, a visitor being {"person", "views": [(day, page)], "did": bits}.

    A person is drawn whole into one set before anything is fitted, both devices together.
    """
    rng = random.Random(SEED + 1)
    order = [name for name, size in SETS for _ in range(size)]
    rng.shuffle(order)
    left = dict(SETS)
    sets = {name: [] for name, _ in SETS}
    person = 0
    slot = 0
    while any(left.values()):
        name = order[slot % len(order)]
        slot += 1
        if not left[name]:
            continue
        views, did = _person(rng)
        if rng.random() < 0.06:  # two people share a device
            more, also = _person(rng)
            views, did = views + more, did | also
        parts = [views]
        if left[name] > 1 and rng.random() < 0.05:  # one person, two devices
            first = [v for v in views if rng.random() < 0.6]
            second = [v for v in views if v not in first]
            if len(first) >= 3 and len(second) >= 3:
                parts = [first, second]
        for part in parts:
            sets[name].append({"person": person, "views": _ordered(rng, part), "did": did})
            left[name] -= 1
        person += 1
    return sets
