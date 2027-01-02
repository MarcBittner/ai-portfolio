"""Draws and measures the rolls beforehand, one file a roll, so that a stop loses one roll.

python -m labelcheck.build practice WORKDIR   four practice rolls of 30, then `calibrate` sets the limits
python -m labelcheck.build roll N             one of the six rolls of 40 the page shows
python -m labelcheck.build shrink             after all six: makes the project small enough to keep
"""

import json
import sys
from pathlib import Path

import cv2

from . import artwork, decide, make_labels, measure

DATA = Path(__file__).parent / "data"
RECORD = DATA / "record.json"
PRACTICE_SEED, PAGE_SEED = 1100, 74100
PRACTICE_ROLLS, PAGE_ROLLS = 4, 6


def practice_plan(roll: int) -> tuple[list[str], list[str]]:
    # 12 faulty labels, two of each kind, and 6 odd but good ones in every roll of 30.
    return list(make_labels.FAULTS) * 2, list(make_labels.ODD)


def page_plan(roll: int) -> tuple[list[str], list[str]]:
    # Ten faulty and ten odd but good labels a roll; over six rolls, ten of each kind.
    faults = (list(make_labels.FAULTS) * 10)[(roll - 1) * 10 : roll * 10]
    odd = (list(make_labels.ODD) * 10)[(roll - 1) * 10 : roll * 10]
    return faults, odd


def build_practice(work: Path, roll: int) -> None:
    record = json.loads(RECORD.read_text())
    faults, odd = practice_plan(roll)
    make_labels.make_roll(record, f"P{roll}", PRACTICE_SEED + roll, faults, odd, 30, work)
    rows = measure.measure_folder(work / "photos", record, roll)
    (work / f"measured-{roll}.json").write_text(json.dumps(rows) + "\n")


def build_roll(roll: int) -> None:
    record = json.loads(RECORD.read_text())
    faults, odd = page_plan(roll)
    make_labels.make_roll(record, f"R{roll}", PAGE_SEED + roll, faults, odd, 40, DATA)
    rows = measure.measure_folder(DATA / "photos", record, roll)
    (DATA / "measurements").mkdir(exist_ok=True)
    text = "[\n" + ",\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n]\n"
    (DATA / "measurements" / f"roll-{roll}.json").write_text(text)


def shrink() -> None:
    """Keeps in full size every photo that some setting holds or that is faulty; the rest go smaller.

    The measurements were taken from the full photos before this step.
    """
    record = json.loads(RECORD.read_text())
    limits = json.loads((DATA / "limits.json").read_text())
    for roll in range(1, PAGE_ROLLS + 1):
        answers = json.loads((DATA / "answers" / f"R{roll}.json").read_text())
        for m in json.loads((DATA / "measurements" / f"roll-{roll}.json").read_text()):
            held = any(decide.decide(m, record, limits, s)["decision"] == "person" for s in decide.SETTINGS)
            path = DATA / "photos" / f"{m['id']}.jpg"
            photo = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
            full = held or answers[m["id"]]["bad"] or m["id"] == "R1-01"
            if not full and photo.shape[1] == make_labels.PHOTO[0]:
                small = cv2.resize(photo, (420, 276), interpolation=cv2.INTER_AREA)
                cv2.imwrite(str(path), small, [cv2.IMWRITE_JPEG_QUALITY, 70])
    artwork.render(record).save(DATA / "approved.png", optimize=True)


if __name__ == "__main__":
    if sys.argv[1] == "practice":
        for number in range(1, PRACTICE_ROLLS + 1):
            build_practice(Path(sys.argv[2]), number)
            print("practice roll", number)
    elif sys.argv[1] == "shrink":
        shrink()
    else:
        build_roll(int(sys.argv[2]))
        print("roll", sys.argv[2])
