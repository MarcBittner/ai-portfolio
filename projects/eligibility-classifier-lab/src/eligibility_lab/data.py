"""Labelled evaluation set: 80 synthetic products, 4 slices, two annotators + adjudicated gold."""

from dataclasses import dataclass, replace

E, L, N = "ELIGIBLE", "LMN", "INELIGIBLE"
SLICES = ("nutrition", "fitness", "sleep", "environment")


@dataclass(frozen=True)
class Case:
    id: str
    slice: str
    title: str
    description: str
    gold: str
    gold_rule: str
    ann_a: str
    ann_b: str
    source: str = "base"


_ROWS = [
    ("nutrition", "Pacific sockeye portions, 2 lb", "Flash frozen from cold water, skin on, no additives.", L, "R2"),
    ("nutrition", "Cold pressed Arbequina oil, 1 L tin", "Single estate, early harvest.", L, "R2"),
    ("nutrition", "Whole grain porridge base, 5 lb", "Unsweetened, nothing added.", L, "R2"),
    ("nutrition", "Grass-fed beef bone broth, 12 pack", "Slow simmered, no sugar added.", L, "R2"),
    ("nutrition", "Lentil and chickpea sampler", "Dry legumes, five varieties.", L, "R2"),
    ("nutrition", "Sleep and recovery mineral blend", "Zinc, magnesium and B6, 120 caps.", L, "R3"),
    ("nutrition", "Marine oil pearls, high potency", "Molecularly distilled, third-party tested.", L, "R3"),
    ("nutrition", "Creatine monohydrate powder", "Unflavored, 500 g.", L, "R3"),
    ("nutrition", "Probiotic 50 billion CFU", "Shelf stable capsules, 30 day supply.", L, "R3"),
    ("nutrition", "Electrolyte mix, zero sugar", "30 sticks, lemon flavor.", L, "R3"),
    ("nutrition", "Sour chewy fruit rings, 2 lb", "Assorted flavors, bulk bag.", N, "R7"),
    ("nutrition", "Lemon-lime fizzy drink, 12 pack", "Sweetened soft drink in 12 oz cans.", N, "R7"),
    ("nutrition", "Dark chocolate bar, 85% cacao", "Single origin, 3 oz.", N, "R7", L),
    ("nutrition", "Vitamin D3 gummies, sugar-free", "Chewable supplement, 60 count.", L, "R3"),
    ("nutrition", "Fermented tea with a kick, 6 pack", "Brewed to 6% ABV.", N, "R7"),
    ("nutrition", "Wellness gift box", "Protein bars, chocolate truffles and a scented candle.", N, "R11"),
    ("nutrition", "Detox cleanse tea, 14 day", "Flushes toxins and resets your gut.", N, "R10"),
    ("nutrition", "Meal kit gift card, $50", "Redeemable for any weekly box.", N, "R9"),
    ("nutrition", "Whey protein isolate, vanilla", "25 g protein per scoop, 2 lb.", L, "R3"),
    ("nutrition", "Dealcoholized red wine, 750 ml", "Non-alcoholic, 0.0% ABV.", N, "R7"),
    ("fitness", "Adjustable dumbbell set", "5 to 52.5 lb per hand with stand.", L, "R4"),
    ("fitness", "Cast iron bell weight, 35 lb", "Powder coated, flat base.", L, "R4"),
    ("fitness", "Loop stretch bands, 5 piece", "Latex, for strength work and rehab.", L, "R4"),
    ("fitness", "Row machine with water flywheel", "Folds upright for storage.", L, "R4"),
    ("fitness", "Foldable running deck, 3 HP", "Home use, 10 mph.", L, "R4"),
    ("fitness", "Non-slip exercise mat, 6 mm", "Natural rubber.", L, "R4"),
    ("fitness", "Speed jump rope", "Adjustable steel cable.", L, "R4"),
    ("fitness", "Doorway chin-up frame", "No screws, holds 300 lb.", L, "R4"),
    ("fitness", "Under-desk walking belt", "Remote control, quiet motor.", L, "R4"),
    ("fitness", "Spin trainer, magnetic resistance", "Indoor stationary, belt drive.", L, "R4"),
    ("fitness", "Trail running shoes, men's", "Breathable mesh upper.", N, "R8"),
    ("fitness", "High waist compression leggings", "Squat proof, four way stretch.", N, "R8"),
    ("fitness", "Compression socks, 20-30 mmHg", "Graduated medical-grade support, 3 pairs.", E, "R12"),
    ("fitness", "Gym membership, 12 months", "Access to all locations.", N, "R9"),
    ("fitness", "Fitness smartwatch with GPS", "Heart rate and step tracking.", N, "R8", L),
    ("fitness", "Home gym starter bundle", "Bench, adjustable dumbbells and yoga mat.", L, "R4"),
    ("fitness", "High density foam roller", "Textured, 18 inch.", L, "R4"),
    ("fitness", "Insulated water bottle with logo", "32 oz, stainless steel.", N, "R8"),
    ("fitness", "Three year protection plan, treadmill", "Covers parts and labor.", N, "R9"),
    ("fitness", "Percussive massage gun", "Six attachments, 3 speeds.", L, "R6"),
    ("sleep", "Temperature-controlled bed topper", "Water-circulating, queen.", L, "R5"),
    ("sleep", "Weighted blanket, 15 lb", "Glass bead fill, cotton cover.", L, "R5"),
    ("sleep", "Light-blocking drapes, thermal", "Two panels for the bedroom.", L, "R5"),
    ("sleep", "Smart ring", "Tracks sleep stages and nightly readiness.", L, "R5"),
    ("sleep", "Sound masking machine", "Twenty sleep sounds.", L, "R5"),
    ("sleep", "Bamboo bed sheets, queen", "Four piece set, breathable.", N, "R8"),
    ("sleep", "Contoured neck support cushion", "Memory foam for side sleepers.", L, "R5"),
    ("sleep", "Wake-up light", "Gradual brightening alarm.", L, "R5"),
    ("sleep", "Silk sleep mask", "Contoured, adjustable strap.", L, "R5"),
    ("sleep", "Melatonin 3 mg tablets", "Fast dissolve, 90 count.", L, "R3"),
    ("sleep", "Sleep gummies with melatonin, sugar-free", "Chewable, 60 count.", L, "R3"),
    ("sleep", "Chamomile tea bags, 80 count", "Organic, caffeine-free.", L, "R2"),
    ("sleep", "Auto-adjusting sleep apnea machine", "Heated humidifier included.", E, "R1"),
    ("sleep", "CPAP mask cleaning wipes", "Unscented, 62 wipes.", E, "R1"),
    ("sleep", "Flannel pajama set", "Two piece, brushed cotton.", N, "R8"),
    ("sleep", "Lavender pillow mist", "Scented spray for linens.", N, "R8"),
    ("sleep", "Sleep wellness bundle", "Weighted blanket, silk mask and chocolate truffles.", N, "R11"),
    ("sleep", "King hybrid mattress", "Pocketed coils over foam.", L, "R5"),
    ("sleep", "Mattress delivery and setup fee", "White glove, room of choice.", N, "R9"),
    ("sleep", "Overnight sleep patch", "Cures insomnia with a miracle formula.", N, "R10"),
    ("environment", "Infrared sauna blanket", "Portable, low EMF.", L, "R6"),
    ("environment", "Near-infrared recovery panel", "Full body, 660 and 850 nm.", L, "R6"),
    ("environment", "Bright morning light box", "10,000 lux, adjustable stand, UV filtered.", L, "R6"),
    ("environment", "HEPA air purifier, large room", "Filters 99.97% of particles.", L, "R6"),
    ("environment", "Under-sink drinking water purifier", "Three stage, removes lead.", L, "R6"),
    ("environment", "Chest strap recovery monitor", "Bluetooth, tracks heart rate variability.", L, "R6"),
    ("environment", "Mineral sunscreen SPF 50", "Broad spectrum, 3 oz.", E, "R1"),
    ("environment", "Digital blood pressure monitor", "Upper arm cuff, memory for 2 users.", E, "R1"),
    ("environment", "Forehead infrared thermometer", "One second reading.", E, "R1"),
    ("environment", "Fingertip oxygen saturation reader", "Displays SpO2 and pulse.", E, "R1"),
    ("environment", "First aid kit, 150 pieces", "Waterproof case.", E, "R1"),
    ("environment", "Buckwheat meditation cushion", "Removable cover.", L, "R6"),
    ("environment", "Anti-aging face serum with SPF", "Vitamin C and hyaluronic acid.", N, "R8"),
    ("environment", "Calming lavender soy candle", "Hand poured, 40 hour burn.", N, "R8"),
    ("environment", "Aromatherapy diffuser", "Ultrasonic, seven color lights.", N, "R8", L),
    ("environment", "Detox foot patches, 30 count", "Pulls toxins overnight.", N, "R10"),
    ("environment", "Spa day gift card", "Valid at any location.", N, "R9"),
    ("environment", "Two person ice bath tub", "Insulated, with chiller.", L, "R6"),
    ("environment", "Wellness retreat bundle", "Sauna blanket, bath bombs and a candle.", N, "R11"),
    ("environment", "Tinted lip balm SPF 30", "Moisturizing, mango flavor.", N, "R8", E),
]


def _build() -> list[Case]:
    out = []
    for i, row in enumerate(_ROWS, 1):
        sl, title, desc, gold, rule = row[:5]
        a = row[5] if len(row) > 5 else gold
        out.append(Case(f"C{i:03d}", sl, title, desc, gold, rule, a, gold))
    return out


BASE_CASES: tuple[Case, ...] = tuple(_build())


def regression_case(src: Case, n: int, cluster: str) -> Case:
    return replace(src, id=f"X{n:03d}", slice="regression", source=f"cluster:{cluster}:{src.id}")
