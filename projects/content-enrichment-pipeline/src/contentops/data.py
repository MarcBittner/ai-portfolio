"""Synthetic journal drafts for a fictional trail-gear shop. No real brand or person."""

SEED = {
    "ridgeline-shell": {
        "title": "Meet the Ridgeline: a 480 g three-layer rain shell for long hiking days",
        "slug": "meet-the-ridgeline", "category": "product-launch",
        "body": ("The Ridgeline is a three-layer rain shell that weighs 480 g in size medium. The membrane is rated at 20,000 mm "
                 "hydrostatic head and every seam is taped.\n\nWe tested it on 14 trail days in sustained rain. The hood adjusts "
                 "with one hand and the pit zips open without taking the pack off."),
    },
    "reproof-guide": {
        "title": "How to reproof a rain jacket at home in 30 minutes",
        "slug": "reproof-a-rain-jacket", "category": "how-to",
        "body": ("When water stops beading on the fabric it is time to restore the DWR coating. Wash the jacket, tumble it dry "
                 "on low, then apply a wash-in treatment.\n\nA 30 minute cycle is enough. Patch any small tears before you "
                 "start and re-waterproof the seams with tape if they have lifted."),
    },
    "take-back": {
        "title": "Our 2026 take-back programme returned 12,400 jackets to use",
        "slug": "take-back-2026", "category": "sustainability",
        "body": ("In 2026 customers handed back 12,400 worn jackets. We repaired 7,900 of them for resale and sent the rest to "
                 "a recycling partner that turns shell fabric into new yarn.\n\nThe take-back counter is open in every shop."),
    },
    "boot-sizing": {
        "title": "Winter boot sizing: how to choose a half size for thick socks",
        "slug": "winter-boot-sizing", "category": "care-guide",
        "body": ("Thick winter socks change the fit of a boot. Use the size chart, measure at the end of the day and go up a "
                 "half size if you wear heavy wool.\n\nCheck lacing at the ankle: a boot that lifts in the heel will blister "
                 "on a long snow descent."),
    },
    "overclaim": {
        "title": "The Summit Jacket: guaranteed to never leak, best in the world",
        "slug": "summit-jacket", "category": "product-launch",
        "body": ("The Summit Jacket comes with a lifetime guarantee and we promise it never leaks. It is 100% waterproof "
                 "in every condition and the best in the world for the mountains.\n\nIt packs into its own pocket."),
    },
    "rucksack-note": {
        "title": "What the crew carried on the long loop",
        "slug": "crew-long-loop", "category": "company-news",
        "body": ("Four of us walked the long loop over three days with a rucksack each. Every strap was adjusted twice and "
                 "the bags held up. Nobody wanted to carry more than 9 kg.\n\nWe will post the full list next month."),
    },
}

TAG_EVAL = [
    ("Our new shell has taped seams and a 20,000 mm membrane for heavy rain", "waterproof"),
    ("Restore the DWR coating and patch small tears before reproofing", "repair"),
    ("Bring your old jackets to the take-back counter for recycling", "recycling"),
    ("Pick a half size up using the size chart for thick socks", "sizing"),
    ("A synthetic fill keeps its warmth when wet and the down fill packs small", "insulation"),
    ("Plan the summit hike and check the trail conditions first", "hiking"),
    ("Pitch the tent on flat ground and light the stove away from the door", "camping"),
    ("Snow and frost start in November so pack winter layers", "winter"),
    ("The outsole grips on wet rock and the lacing locks the heel", "footwear"),
    ("A daypack with a hip belt carries the load on your hips", "packs"),
    ("Membrane and seam tape keep rain out of the jacket", "waterproof"),
    ("Stitch a small mend in the sleeve with a repair kit", "repair"),
    ("Second life for old fleeces through our recycling partner", "recycling"),
    ("Not sure about your size? Our fit guide helps", "sizing"),
    ("Keep your feet dry on the mountain path", "footwear"),
    ("Stay warm when the temperature drops", "insulation"),
    ("What the crew thought about the evening meeting", None),
    ("Quarterly results and shop opening hours", None),
]

CLAIM_EVAL = [
    ("Lifetime guarantee on every zip", True), ("We guarantee it", True), ("The best in the world", True),
    ("It is 100% waterproof", True), ("This pack never breaks", True), ("A number one seller", True),
    ("Weighs 480 g with taped seams", False), ("Tested on 14 trail days", False), ("Rated at 20,000 mm hydrostatic head", False),
    ("Free repairs for two years", False),
]

GROUND_EVAL = [
    ("The Ridgeline weighs 480 g.", "weighs 480 g and 20,000 mm", True),
    ("It is rated at 20,000 mm.", "weighs 480 g and 20,000 mm", True),
    ("Tested over 30 days.", "weighs 480 g and 20,000 mm", False),
    ("A light rain shell.", "weighs 480 g", True),
    ("It lasts 10 years.", "weighs 480 g", False),
    ("", "weighs 480 g", False),
]
