"""Synthetic web: three topics, 14 pages each. All sites, dates and figures are invented.

`kind` is the ground-truth label used only by the eval: original | syndicated | spam | stale | offtopic.
"""

from dataclasses import dataclass

NOW = "2026-12-01"


@dataclass(frozen=True)
class Page:
    id: str
    topic: str
    site: str
    title: str
    date: str
    body: str
    kind: str


@dataclass(frozen=True)
class Topic:
    id: str
    query: str
    note: str


TOPICS = [
    Topic("power-bank", "can I fly with a lithium power bank", "Air travel, battery rules."),
    Topic("sourdough", "why does my sourdough starter smell like nail polish",
          "Baking, fermentation troubleshooting."),
    Topic("heat-pump", "how do I restart a heat pump after a power outage",
          "Home HVAC, safe reset."),
]

_O, _S, _SP, _ST, _OT = "original", "syndicated", "spam", "stale", "offtopic"


def _syndicate(body: str, site: str) -> str:
    parts = body.split(". ")
    kept = parts[:2] + parts[3:] if len(parts) > 4 else parts
    return f"Originally published elsewhere, shared by {site}. " + ". ".join(kept) + \
        " Subscribe to our newsletter for more."


def _spam(kw: str, what: str) -> str:
    return (f"{kw} {kw} best {kw}. Looking for the best {kw}? We reviewed the top {what} so you "
            f"do not have to. Buy now and use discount code SAVE20 for {kw}. As an Amazon "
            f"Associate we earn from qualifying purchases. Best deals on {kw} this week, click "
            f"here, {kw} {what} cheap, {kw} {what} reviews, {kw} {what} deals. Best {kw} 2026.")


_PB_BODY1 = (
    "Power banks must travel in your carry-on bag, never in checked luggage. Most "
    "airlines allow a lithium power bank up to 100 Wh without approval. Between 100 and "
    "160 Wh you need the airline's approval before you fly. Tape over the terminals or "
    "keep each power bank in its own pouch to prevent short circuits.")

_PB = [
    Page("pb-1", "power-bank", "flightnotes.example", "Power banks on planes: the cabin rule",
         "2026-09-14",
         "Power banks must travel in your carry-on bag, never in checked luggage. Most airlines "
         "allow a lithium power bank up to 100 Wh without approval. Between 100 and 160 Wh you "
         "need the airline's approval before you fly. Tape over the terminals or keep each "
         "power bank in its own pouch to prevent short circuits.", _O),
    Page("pb-2", "power-bank", "airsafety-desk.example", "Do not use a power bank during the flight",
         "2026-10-20",
         "New cabin notices ask passengers not to use or charge a power bank while the aircraft "
         "is in the air. Keep it switched off and in sight, for example in the seat pocket, so "
         "crew can reach it if it overheats. Spare lithium batteries of any kind are cabin "
         "baggage only.", _O),
    Page("pb-3", "power-bank", "travelwiki.example", "Reading the Wh label on a power bank",
         "2026-06-02",
         "Airline limits are in watt-hours, printed on the lithium power bank label; if you only "
         "see mAh, multiply by the voltage and divide by 1000. A 20,000 mAh bank at 3.7 V is 74 Wh, under the 100 Wh limit. Banks "
         "with no readable label are often refused at the gate.", _O),
    Page("pb-4", "power-bank", "carryon-club.example", "10 things to check before you pack batteries",
         "2026-08-11",
         "1. Check the Wh rating on every lithium power bank before you fly. 2. Pack batteries in the cabin, not the "
         "hold. 3. Protect terminals with tape. 4. Bring no more spare batteries than the "
         "airline allows, usually two between 100 and 160 Wh. 5. Keep devices fully off, not in "
         "sleep mode. Airlines can ask to see each power bank at security.", _O),
    Page("pb-5", "power-bank", "gatepost.example", "Power banks on planes: the cabin rule",
         "2026-09-30", _syndicate(_PB_BODY1, "gatepost.example"), _S),
    Page("pb-6", "power-bank", "bagbuddies.example", "Power banks on planes: the cabin rule",
         "2026-10-05", _syndicate(_PB_BODY1, "bagbuddies.example"), _S),
    Page("pb-7", "power-bank", "powerdeals-hq.example", "Top 10 Best Power Banks 2026 - Buy Now",
         "2026-11-10", _spam("power bank", "lithium"), _SP),
    Page("pb-8", "power-bank", "gearpicks.example", "Best Lithium Power Bank for Flying: Deals",
         "2026-11-18", _spam("lithium power bank fly", "travel"), _SP),
    Page("pb-9", "power-bank", "chargezone.example", "Best Power Bank Fly Lithium Cheap",
         "2026-11-21", _spam("fly lithium power bank", "airline"), _SP),
    Page("pb-10", "power-bank", "oldtravel.example", "You can charge your power bank on board",
         "2022-03-08",
         "Passengers may carry a lithium power bank in the cabin and charge phones from it during "
         "the flight. Checked bags are fine for spare power banks if they are wrapped. There is "
         "no watt-hour limit for personal electronics.", _ST),
    Page("pb-11", "power-bank", "flyforum-archive.example", "Spare batteries in checked bags: fine?",
         "2021-06-17",
         "Several readers say a lithium power bank in a checked bag was never questioned. "
         "Pack it in the suitcase wrapped in a sock and you will be fine when you fly.", _ST),
    Page("pb-12", "power-bank", "phonebattery.example", "How lithium batteries age",
         "2026-04-03",
         "A lithium cell loses capacity with every charge cycle and with heat. Keeping a phone "
         "between 20 and 80 percent charge slows the loss. Fast charging produces more heat.", _OT),
    Page("pb-13", "power-bank", "kitelab.example", "Flying a kite near an airport",
         "2026-05-19",
         "Kite flying close to an airport is restricted in many regions. Fly under 120 metres "
         "and keep away from approach paths. A lightweight power bank is useful for charging "
         "a camera at the field.", _OT),
    Page("pb-14", "power-bank", "pointsnerd.example", "Which airline lounge is best in Europe",
         "2026-07-23",
         "Lounge access depends on fare class and card. Showers and quiet rooms are common "
         "perks. Seating and food vary by airport.", _OT),
]

_SD_BODY = (
    "A smell like nail polish remover is acetone, a sign that the starter is hungry. The yeast "
    "has used up its flour and is producing solvents. Feed the starter more often, with a "
    "larger share of fresh flour, and the smell fades within two or three feedings. Keeping it "
    "somewhere warmer also helps it digest the flour faster.")

_SD = [
    Page("sd-1", "sourdough", "crumbclub.example", "Sourdough starter smells like acetone: it is hungry",
         "2026-08-02", _SD_BODY, _O),
    Page("sd-2", "sourdough", "levainlab.example", "Fixing a hungry starter in three feedings",
         "2026-10-09",
         "Discard all but 20 grams, then feed with 40 grams of flour and 40 grams of water. "
         "Repeat every 12 hours until the nail polish smell of your sourdough starter turns to a "
         "mild yogurt tang. A "
         "starter kept at 24 C recovers sooner than one in a cold kitchen. Do not throw it away: "
         "the smell is fixable.", _O),
    Page("sd-3", "sourdough", "doughwise.example", "Starter smells: what each odor means",
         "2026-05-27",
         "A nail polish smell in a sourdough starter means hunger, vinegar means too acidic, and a pink streak "
         "means contamination and the starter should be discarded. A boozy smell is alcohol "
         "from long fermentation. Feed more often and the odor usually settles.", _O),
    Page("sd-4", "sourdough", "ovenchat.example", "7 reasons your starter is not bubbling",
         "2026-09-12",
         "1. The kitchen is too cold. 2. The flour is bleached. 3. The water is chlorinated. "
         "4. The jar is too small. 5. You feed too rarely, so the yeast runs out of food and "
         "the starter smells like nail polish. 6. The lid is airtight. 7. The ratio is too wet.",
         _O),
    Page("sd-5", "sourdough", "breadreads.example", "Sourdough starter smells like acetone: it is hungry",
         "2026-09-01", _syndicate(_SD_BODY, "breadreads.example"), _S),
    Page("sd-6", "sourdough", "kitchenfeed.example", "Sourdough starter smells like acetone: it is hungry",
         "2026-09-19", _syndicate(_SD_BODY, "kitchenfeed.example"), _S),
    Page("sd-7", "sourdough", "bakedeals.example", "Top 10 Best Sourdough Starter Kits - Buy Now",
         "2026-11-02", _spam("sourdough starter smell", "kits"), _SP),
    Page("sd-8", "sourdough", "flourpicks.example", "Best Sourdough Starter Smell Nail Polish Deals",
         "2026-11-14", _spam("sourdough starter nail polish smell", "baking"), _SP),
    Page("sd-9", "sourdough", "yeastshop.example", "Sourdough Starter Nail Polish Smell Cheap",
         "2026-11-20", _spam("starter smell like nail polish sourdough", "yeast"), _SP),
    Page("sd-10", "sourdough", "oldbaker.example", "Starter smells bad? Throw it out and begin again",
         "2020-02-14",
         "If your sourdough starter smells like nail polish it has gone bad. Throw it out and "
         "begin again with fresh flour. A starter that smells wrong cannot be saved.", _ST),
    Page("sd-11", "sourdough", "breadboard-archive.example", "Never feed a starter more than once a day",
         "2019-11-30",
         "Feeding more than once a day weakens a sourdough starter. If it smells strongly of "
         "solvent, stop feeding for a week and let it rest in the fridge.", _ST),
    Page("sd-12", "sourdough", "scentlab.example", "Why nail polish smells strong",
         "2026-03-15",
         "Nail polish remover contains acetone, which evaporates fast and gives off sharp fumes. "
         "Use it in a ventilated room and keep it away from flames.", _OT),
    Page("sd-13", "sourdough", "gardenhub.example", "Starter plants for a shady balcony",
         "2026-04-21",
         "A starter set of ferns and hostas does well on a shady balcony. Water when the top "
         "centimetre of soil is dry. Avoid direct afternoon sun.", _OT),
    Page("sd-14", "sourdough", "rollingpin.example", "Choosing a rolling pin",
         "2026-06-30",
         "French pins taper at the ends and give control. Heavy marble pins keep dough cold. "
         "Wash wooden pins by hand.", _OT),
]

_HP_BODY = (
    "After a power outage, wait at least five minutes before restarting a heat pump so the "
    "pressure in the compressor can equalize. Set the thermostat to off, then back to heat or "
    "cool. Most units have a built-in delay and will start on their own after the wait. Do "
    "not flip the outdoor disconnect repeatedly, because every restart stresses the compressor.")

_HP = [
    Page("hp-1", "heat-pump", "homeclimate.example", "Restarting a heat pump after an outage",
         "2026-10-28", _HP_BODY, _O),
    Page("hp-2", "heat-pump", "hvac-guide.example", "Heat pump will not start after a power cut",
         "2026-09-05",
         "First confirm the indoor breaker and the outdoor disconnect are on, then check the "
         "thermostat has power and is set to heat or cool. Reset the breaker once if it tripped. "
         "If the outdoor fan runs but the compressor does not, wait the full five minutes for "
         "the delay to finish before calling a technician.", _O),
    Page("hp-3", "heat-pump", "warmhouse.example", "Heat pump reset: what is safe to do yourself",
         "2026-07-16",
         "Safe steps to restart a heat pump after a power outage: thermostat off and on, one breaker reset, clearing leaves from the outdoor "
         "unit. Never open the panel of the outdoor unit. If the heat pump trips the breaker a "
         "second time, stop and call a technician.", _O),
    Page("hp-4", "heat-pump", "dwellmag.example", "8 checks when your heat pump is dead",
         "2026-08-30",
         "1. Is the thermostat showing a display? 2. Is the breaker on? 3. Did the outage reset "
         "the schedule? 4. Is the filter clean? 5. Wait five minutes after power returns so the "
         "compressor can restart safely. 6. Look for ice on the outdoor unit. 7. Check "
         "the condensate drain. 8. Book a service visit.", _O),
    Page("hp-5", "heat-pump", "hvacfeed.example", "Restarting a heat pump after an outage",
         "2026-11-03", _syndicate(_HP_BODY, "hvacfeed.example"), _S),
    Page("hp-6", "heat-pump", "houselinks.example", "Restarting a heat pump after an outage",
         "2026-11-09", _syndicate(_HP_BODY, "houselinks.example"), _S),
    Page("hp-7", "heat-pump", "heatdeals.example", "Top 10 Best Heat Pump Deals - Buy Now",
         "2026-11-12", _spam("heat pump restart", "units"), _SP),
    Page("hp-8", "heat-pump", "climatepicks.example", "Best Heat Pump Restart Power Outage Cheap",
         "2026-11-19", _spam("heat pump restart outage", "HVAC"), _SP),
    Page("hp-9", "heat-pump", "coolshop.example", "Heat Pump Power Outage Restart Discount",
         "2026-11-24", _spam("restart heat pump power outage", "heating"), _SP),
    Page("hp-10", "heat-pump", "oldhvac.example", "Hold the reset button for 30 seconds",
         "2021-01-19",
         "To restart a heat pump after a power outage, flip the outdoor disconnect off and on "
         "immediately and hold the red reset button for 30 seconds. No wait is needed.", _ST),
    Page("hp-11", "heat-pump", "diyboard-archive.example", "Bypass the compressor delay timer",
         "2020-10-04",
         "Jumper the delay timer on the board so the heat pump restarts at once after a "
         "power outage. It saves waiting.", _ST),
    Page("hp-12", "heat-pump", "gridwatch.example", "Why power outages happen in winter",
         "2026-02-11",
         "Ice on lines and high demand cause most winter power outages. Utilities publish "
         "restoration estimates in their outage maps.", _OT),
    Page("hp-13", "heat-pump", "yogaflow.example", "Restart your morning routine",
         "2026-01-08",
         "A calm morning restart means water, light stretching and no phone for ten minutes. "
         "Pump up the energy with a short walk.", _OT),
    Page("hp-14", "heat-pump", "bikepump.example", "Choosing a floor pump for your bike",
         "2026-05-12",
         "A floor pump with a pressure gauge makes tyre pressure easy to set. A heat-resistant "
         "hose lasts longer in a hot garage.", _OT),
]

PAGES: list[Page] = _PB + _SD + _HP
BY_ID = {p.id: p for p in PAGES}
