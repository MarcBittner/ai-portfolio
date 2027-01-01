"""A made-up field manual and made-up work orders. None of it is a real procedure."""
from __future__ import annotations

import re
from dataclasses import dataclass

from manualdesk import retrieve


@dataclass(frozen=True)
class Page:
    number: int
    revised: str
    title: str
    text: str


@dataclass(frozen=True)
class Need:
    what: str
    query: str


@dataclass(frozen=True)
class Order:
    number: int
    title: str
    plain: str
    question: str
    needs: tuple[Need, ...]
    core: int = 1  # the need without which nothing else on the order can be answered


def sentences(page: Page) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", page.text.strip()) if s]


BASE = [
    Page(3, "2025-06-02", "Job briefing before any work",
         "Hold a job briefing at the truck before any tool comes out. "
         "Name the person in charge and write that name on the job sheet. "
         "Every crew member states the nearest point of rescue and the radio channel."),
    Page(4, "2025-03-10", "Isolating and grounding overhead equipment",
         "Open the upstream switch and hang a hold tag with your name on it. "
         "Test for voltage with a rated tester on every conductor before you touch it. "
         "Apply grounds on both sides of the work position, connecting the ground end first. "
         "Remove grounds in the reverse order, line end first."),
    Page(7, "2025-01-20", "Pole transformer: replacing a bushing",
         "Replace a cracked bushing only after the transformer is de-energized and grounded. "
         "Lower the oil below the bushing seat before you loosen the clamp. "
         "Fit a new gasket with every new bushing and never reuse the old gasket. "
         "Tighten the clamp nuts in a cross pattern until the gasket is evenly seated."),
    Page(8, "2025-01-20", "Pole transformer: terminal torque and leak check",
         "Tighten the bushing terminal to 25 foot-pounds with a calibrated torque wrench. "
         "Wipe the bushing seat dry and wait 15 minutes before checking for an oil leak. "
         "A transformer with a wet seat does not go back into service."),
    Page(12, "2025-04-14", "Cutout fuse: replacing a blown fuse link",
         "Find and clear the cause of the fault before you replace a blown fuse link. "
         "Take the fuse holder down with a hot stick and check the tube for tracking or cracks. "
         "Fit a fuse link of the size and speed shown on the pole tag. "
         "Close the cutout with a hot stick while standing to one side, face turned away."),
    Page(15, "2025-02-05", "Substation battery bank: safety and ventilation",
         "Start the battery room exhaust fan and confirm airflow before you open any battery cabinet. "
         "Wear a face shield and acid-resistant gloves at the battery bank. "
         "Keep metal tools insulated and never lay a tool across battery posts."),
    Page(16, "2025-02-05", "Substation battery bank: capacity discharge test",
         "Disconnect the charger before a battery capacity discharge test and log the starting time. "
         "Discharge the bank at the constant current on its nameplate and record every cell voltage "
         "each 30 minutes. "
         "The bank passes the capacity test if it delivers at least 80 percent of rated capacity."),
    Page(21, "2024-11-11", "Power transformer: taking an oil sample",
         "Take the oil sample from the bottom drain valve while the oil is warm. "
         "Flush at least one liter through the valve into a waste can before filling the sample syringe. "
         "Do not take an oil sample in rain or when water can enter the syringe."),
    Page(22, "2024-11-11", "Power transformer: labeling and shipping oil samples",
         "Label each oil sample with the transformer number, oil temperature and date before leaving the site. "
         "Keep the filled syringe in its dark box away from sunlight. "
         "Ship oil samples to the lab within three days of sampling."),
    Page(26, "2025-05-19", "Capacitor bank: discharge before work",
         "Wait at least five minutes after opening a capacitor bank before approaching it. "
         "Short and ground each capacitor unit terminal, because a unit can hold a charge after switching."),
    Page(27, "2025-05-19", "Capacitor bank: replacing a failed unit",
         "Replace a failed capacitor unit only with a unit of the same kvar and voltage rating. "
         "Do not lift a capacitor unit by its bushings. "
         "Measure the capacitance of the new unit and record it on the bank sheet."),
    Page(30, "2025-06-02", "Returning equipment to service and closing the job",
         "Count tools and grounds before the switch is closed to return equipment to service. "
         "The person in charge calls the control room for permission to close the switch. "
         "Record the work done and the time on the work order before leaving."),
]

# Held back until the visitor puts one in.
NEWER = {
    8: Page(8, "2026-11-18", "Pole transformer: terminal torque and leak check",
            "Tighten the bushing terminal to 30 foot-pounds with a calibrated torque wrench. "
            "Wipe the bushing seat dry and wait 30 minutes before checking for an oil leak. "
            "A transformer with a wet seat does not go back into service."),
    16: Page(16, "2026-10-07", "Substation battery bank: capacity discharge test",
             "Disconnect the charger before a battery capacity discharge test and log the starting time. "
             "Discharge the bank at the constant current on its nameplate and record every cell voltage "
             "each 15 minutes. "
             "The bank passes the capacity test if it delivers at least 85 percent of rated capacity."),
}

CHANGES = ["", *(f"new:{n}" for n in NEWER), *(f"out:{p.number}" for p in BASE)]


def page_set(change: str) -> list[Page]:
    """The pages in the manual after one change, newest revision of each."""
    if change not in CHANGES:
        raise ValueError("unknown change")
    kind, _, number = change.partition(":")
    pages = list(BASE)
    if kind == "out":
        pages = [p for p in pages if p.number != int(number)]
    if kind == "new":
        pages.append(NEWER[int(number)])
    return retrieve.newest(pages)


def change_label(change: str) -> str:
    if not change:
        return "Nothing: use the manual as it is"
    kind, _, number = change.partition(":")
    page = next(p for p in BASE if p.number == int(number))
    if kind == "new":
        return f"Put in the newer page {number} ({NEWER[int(number)].revised}): {page.title}"
    return f"Take out page {number}: {page.title}"


ISOLATE = Need("how to isolate and ground before the work",
               "isolate open switch hold tag test voltage apply grounds overhead")
CLOSE = Need("how to return the equipment to service",
             "return equipment to service close switch permission control room")

ORDERS = [
    Order(4102, "Replace a cracked bushing on a pole transformer",
          "A bushing is the insulated post where a wire enters the transformer.",
          "What must we do to replace the cracked bushing and put the transformer back in service?",
          (ISOLATE,
           Need("how to replace the bushing", "replace cracked bushing gasket clamp"),
           Need("how tight the terminal goes and how to check for leaks",
                "bushing terminal torque wrench oil leak check"),
           CLOSE), core=2),
    Order(4117, "Test a substation battery bank",
          "The batteries keep a substation's controls alive when grid power is lost.",
          "How do we test the battery bank safely, and what result passes?",
          (Need("how to stay safe at the batteries", "battery room fan face shield gloves tools posts"),
           Need("how to run the capacity test", "battery capacity discharge test charger current cell voltage"),
           Need("what result passes the test", "battery bank passes capacity test percent rated")), core=2),
    Order(4125, "Replace a blown fuse on a pole",
          "A fuse link is the part that melts to cut power when something goes wrong.",
          "What must we do to replace the blown fuse link?",
          (Need("how to brief the crew", "job briefing person in charge crew rescue radio"),
           Need("how to replace the fuse link", "replace blown fuse link holder cutout hot stick"),
           CLOSE), core=2),
    Order(4133, "Take an oil sample from a substation transformer",
          "A lab reads the transformer's oil to find faults early.",
          "How do we take the oil sample and send it to the lab?",
          (Need("how to take the sample", "take oil sample drain valve flush syringe"),
           Need("how to label and ship it", "label ship oil sample lab syringe"))),
    Order(4140, "Replace a failed capacitor unit",
          "A capacitor bank steadies voltage, and it stays charged for a while after it is switched off.",
          "What must we do to replace the failed capacitor unit?",
          (Need("how to make the capacitor safe to touch", "capacitor bank discharge wait short ground unit"),
           Need("how to replace the unit", "replace failed capacitor unit rating lift measure"),
           CLOSE), core=2),
    Order(4158, "Splice a damaged underground cable",
          "A splice joins two ends of a buried power cable.",
          "What must we do to splice the damaged underground cable?",
          (Need("how to splice an underground cable", "splice underground cable joint sheath conductor"),
           ISOLATE)),
]
