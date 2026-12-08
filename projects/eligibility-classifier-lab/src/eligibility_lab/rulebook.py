"""Synthetic eligibility standard. Fictional, for demonstration; not legal or tax advice."""

from dataclasses import dataclass

ELIGIBLE = "ELIGIBLE"
LMN = "LMN"
INELIGIBLE = "INELIGIBLE"
LABELS = (ELIGIBLE, LMN, INELIGIBLE)
LABEL_TEXT = {
    ELIGIBLE: "qualifies directly",
    LMN: "qualifies with a letter of medical necessity",
    INELIGIBLE: "does not qualify",
}


@dataclass(frozen=True)
class Rule:
    id: str
    name: str
    label: str
    text: str
    cues: tuple[str, ...]


RULES: tuple[Rule, ...] = (
    Rule("R1", "Medical-purpose devices and protection", ELIGIBLE,
         "Devices and supplies whose primary use is monitoring, protecting or treating a medical "
         "condition: blood pressure monitors, thermometers, pulse oximeters, first aid, SPF 30+ "
         "sunscreen, sleep apnea equipment.",
         ("blood pressure", "thermometer", "pulse oximeter", "first aid", "sunscreen", "cpap",
          "bandage", "glucose")),
    Rule("R2", "Whole foods and staples", LMN,
         "Unprocessed or minimally processed food and plain beverages tied to a diet plan: produce, "
         "plain proteins, oils, grains, legumes, broth, tea leaves.",
         ("organic", "wild-caught", "grass-fed", "olive oil", "oats", "lentils", "chickpeas",
          "broth")),
    Rule("R3", "Targeted supplements", LMN,
         "Single-purpose dietary supplements: vitamins, minerals, omega-3, probiotics, creatine, "
         "melatonin, protein and electrolyte powders without sugar.",
         ("vitamin", "magnesium", "omega-3", "probiotic", "creatine", "melatonin", "whey",
          "electrolyte", "tablets")),
    Rule("R4", "Exercise equipment", LMN,
         "Equipment whose primary use is strength or cardio exercise: weights, bands, rowers, "
         "treadmills, bikes, mats, jump ropes, pull-up bars, walking pads, foam rollers.",
         ("dumbbell", "kettlebell", "resistance band", "rower", "treadmill", "yoga mat",
          "jump rope", "pull-up bar", "walking pad", "cycling bike", "foam roller", "bench")),
    Rule("R5", "Sleep systems", LMN,
         "Products whose primary use is improving sleep quality: mattresses, pillows, cooling or "
         "weighted blankets, blackout curtains, white noise, sleep trackers, sleep masks, sunrise "
         "alarms.",
         ("mattress", "weighted blanket", "pillow", "blackout", "white noise", "sleep mask",
          "sleep tracking", "sunrise alarm")),
    Rule("R6", "Light, heat, air, water and stress devices", LMN,
         "Devices for light exposure, heat or cold therapy, clean air and water, stress recovery: "
         "sauna, red light, light therapy lamps, air purifiers, water filters, HRV monitors, "
         "massage guns, cold plunge, meditation cushions.",
         ("sauna", "red light", "light therapy", "air purifier", "water filter", "hrv",
          "massage gun", "cold plunge", "meditation cushion")),
    Rule("R7", "Confectionery, soda and alcohol", INELIGIBLE,
         "Candy, chocolate, sweetened soft drinks, baked sweets and any alcoholic beverage, "
         "including dealcoholized versions of beer and wine.",
         ("candy", "gummies", "chocolate", "cola", "soda", "kombucha", "wine", "beer", "cookie",
          "truffles", "sugar", "soft drink", "abv", "chewy")),
    Rule("R8", "Apparel, cosmetics, home goods and consumer electronics", INELIGIBLE,
         "Clothing, footwear, cosmetics and personal care, scented goods, bedding and household "
         "textiles, branded accessories and general consumer electronics do not qualify even when "
         "sold for wellness.",
         ("shoes", "leggings", "pajama", "serum", "candle", "lip balm", "sheets", "smartwatch",
          "diffuser", "bottle", "mist", "bath bombs", "anti-aging")),
    Rule("R9", "Services, fees and non-goods", INELIGIBLE,
         "Gift cards, memberships, warranties, shipping, setup and delivery fees and subscriptions "
         "are not eligible.",
         ("gift card", "membership", "warranty", "protection plan", "delivery", "setup fee", "subscription")),
    Rule("R10", "Unsupported claims", INELIGIBLE,
         "Products marketed on detox, cleanse, cure or miracle claims without a recognised medical "
         "purpose do not qualify.",
         ("detox", "cleanse", "cures", "miracle")),
    Rule("R11", "Mixed bundles", INELIGIBLE,
         "A bundle is classified by its weakest component: one ineligible item makes the whole "
         "bundle ineligible. A bundle of only eligible items takes the strictest eligible label.",
         ()),
    Rule("R12", "Medical-grade textiles", ELIGIBLE,
         "Textiles sold with a stated medical grade or pressure rating, such as 20-30 mmHg "
         "compression socks, qualify directly.",
         ("mmhg", "medical-grade")),
)

RULE_BY_ID = {r.id: r for r in RULES}
