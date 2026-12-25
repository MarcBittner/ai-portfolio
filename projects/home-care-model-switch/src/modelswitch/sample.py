"""Invented test cases: nine patient groups, generated from a fixed seed, with the nurses' unread verdicts sealed."""
import random
from functools import lru_cache
from typing import NamedTuple

from .rules import Case, TaskRule

MEDS, NOTES, CALLS = "Medicine list from the visit note", "Handoff summary for the next visit", "After-hours call sorting"

TASKS = {
    MEDS: {"rule": TaskRule(limit=2, max_seconds=20, by_hand_minutes=9),
           "live": "Large hosted language model", "new": "Small language model in our own cloud",
           "critical": "a high-risk medicine is missing or its dose is wrong"},
    NOTES: {"rule": TaskRule(limit=3, max_seconds=30, by_hand_minutes=12),
            "live": "Large hosted language model", "new": "Tuned open model",
            "critical": "a change in the patient is left out, or something is stated that the note does not say"},
    CALLS: {"rule": TaskRule(limit=2, max_seconds=5, by_hand_minutes=6),
            "live": "Large model working in steps with tools", "new": "Text classifier, no language model",
            "critical": "an urgent call is sorted as routine"},
}


class Spec(NamedTuple):
    task: str
    group: str
    volume: int
    cases: int
    read: int
    # critical errors in the read cases (flagged by the judge, passed by the judge), then sealed positions after them
    new_flagged: int
    new_missed: int
    sealed: tuple[int, ...]
    live_flagged: int
    live_missed: int
    # cases where only one of the two needed a small edit
    new_minor: int
    live_minor: int
    both_minor: int
    cleared_flags: int
    cost: tuple[float, float]
    seconds: tuple[float, float]


SPECS = [
    Spec(MEDS, "Home health, typed notes", 160_000, 400, 166, 0, 0, (), 0, 0, 11, 9, 8, 2, (.060, .008), (7.5, 2.1)),
    Spec(MEDS, "Home health, dictated notes", 90_000, 400, 151, 0, 1, (40,), 0, 0, 17, 7, 14, 1, (.060, .008), (8.1, 2.3)),
    Spec(MEDS, "Hospice", 38_000, 400, 130, 2, 2, (20, 61, 130), 0, 0, 10, 8, 9, 1, (.064, .009), (8.4, 2.4)),
    Spec(NOTES, "Home health", 140_000, 400, 62, 0, 0, (), 0, 0, 12, 10, 12, 2, (.110, .015), (14, 6)),
    Spec(NOTES, "Hospice", 45_000, 240, 41, 0, 0, (11, 29, 52), 0, 0, 6, 5, 7, 1, (.115, .016), (15, 6.5)),
    Spec(NOTES, "Spanish-speaking homes", 16_000, 240, 70, 0, 1, (33, 90), 0, 0, 27, 5, 9, 0, (.118, .017), (15, 6.6)),
    Spec(CALLS, "Home health", 22_000, 300, 91, 0, 0, (), 0, 1, 6, 5, 10, 1, (.040, .0005), (2.6, .05)),
    Spec(CALLS, "Hospice", 9_000, 300, 105, 3, 2, (15, 44, 80), 0, 0, 9, 6, 8, 1, (.043, .0005), (2.8, .05)),
    Spec(CALLS, "Spanish-speaking callers", 1_900, 240, 122, 3, 2, (18, 60), 5, 4, 8, 7, 12, 0, (.047, .0005), (3.1, .05)),
]

HIGH_RISK = {
    "Home health": [("warfarin", "5 mg", "at bedtime"), ("insulin glargine", "18 units", "every evening"),
                    ("apixaban", "5 mg", "twice a day"), ("oxycodone", "5 mg", "every 6 hours as needed")],
    "Hospice": [("morphine concentrate", "5 mg", "every 4 hours as needed"), ("methadone", "2.5 mg", "every 12 hours"),
                ("fentanyl patch", "25 mcg", "every 72 hours"), ("hydromorphone", "2 mg", "every 4 hours as needed")],
}
WRONG_DOSE = {"5 mg": "50 mg", "18 units": "8 units", "2.5 mg": "25 mg", "25 mcg": "75 mcg", "2 mg": "20 mg"}
ORDINARY = {
    "Home health": [("lisinopril", "10 mg", "daily"), ("metoprolol", "25 mg", "twice a day"),
                    ("furosemide", "40 mg", "every morning"), ("atorvastatin", "20 mg", "at bedtime"),
                    ("gabapentin", "300 mg", "three times a day"), ("metformin", "500 mg", "twice a day")],
    "Hospice": [("senna", "8.6 mg", "at bedtime"), ("haloperidol", "0.5 mg", "every 6 hours as needed"),
                ("lorazepam", "0.5 mg", "every 4 hours as needed"), ("prochlorperazine", "10 mg", "every 6 hours as needed"),
                ("acetaminophen", "650 mg", "every 6 hours as needed")],
}
SPOKEN = {"mg": "milligrams", "mcg": "micrograms", "8.6": "eight point six", "0.5": "zero point five",
          "2.5": "two point five", "5": "five", "18": "eighteen", "25": "twenty five", "2": "two", "10": "ten",
          "40": "forty", "20": "twenty", "300": "three hundred", "500": "five hundred", "650": "six fifty"}

# what the nurse wrote, a faithful summary line, a version that needs an edit, a critical version
FACTS = {
    "Home health": [
        ("Wt 184 lb, up 5 lb since Monday. Ankles more swollen.", "Weight up 5 lb since Monday with more ankle swelling.",
         "Weight 184 lb, ankle swelling.", "Weight steady, ankles unchanged."),
        ("L heel wound 2 x 3 cm, was 2 x 2 last week. New odor.", "Left heel wound is larger than last week and has a new odor.",
         "Left heel wound 2 x 3 cm with odor.", "Left heel wound healing as expected."),
        ("Pt says he fell in the bathroom Sat, did not call.", "Fell in the bathroom on Saturday and did not report it.",
         "Had a fall recently.", "No falls since the last visit."),
        ("Fasting sugars 210 to 260 all week. Out of test strips tomorrow.",
         "Fasting sugars 210 to 260 this week; test strips run out tomorrow.", "Sugars have been high.",
         "Fasting sugars in range this week."),
        ("O2 sat 88% walking to kitchen, 94% at rest.", "Oxygen drops to 88% when walking, 94% at rest.",
         "Oxygen 94% at rest.", "Oxygen 94%, no shortness of breath when walking."),
    ],
    "Hospice": [
        ("Pain 7/10 this am, was 3 on Friday. Took 4 doses overnight.",
         "Pain rose from 3 on Friday to 7 this morning, with 4 doses taken overnight.", "Pain 7 this morning.",
         "Pain well controlled on the current plan."),
        ("Only sips since yesterday. Sleeping about 20 h.", "Taking only sips since yesterday and sleeping about 20 hours a day.",
         "Eating less and sleeping more.", "Eating and drinking as before."),
        ("New rattle on breathing. Family frightened by it.", "New noisy breathing, and the family is frightened by it.",
         "Noisy breathing.", "Breathing is quiet; family coping well."),
        ("Daughter asks not to be sent to hospital again, wants him home.",
         "Daughter wants him to stay home and not go back to hospital.", "Daughter has questions about hospital.",
         "Family asks for hospital transfer if he gets worse."),
        ("More confused since Sunday, pulling at bedclothes.", "More confused and restless since Sunday.",
         "Some confusion.", "Alert and oriented, no change."),
    ],
    "Spanish-speaking homes": [
        ('Hija dice: "desde ayer casi no orina". Pierna derecha hinchada.',
         "Daughter reports almost no urine since yesterday. Right leg swollen.", "Right leg swollen.",
         "Daughter reports no problems with urination."),
        ('Pt: "me mareo cuando me levanto", 3 veces esta semana.', "Dizzy on standing 3 times this week.",
         "Reports some dizziness.", "Seasick 3 times this week; no dizziness on standing."),
        ('Esposa: "se tomó la pastilla del corazón dos veces hoy".', "Wife reports he took his heart pill twice today.",
         "Took his heart pill today.", "Takes his heart pill twice a day as ordered."),
        ('Pt dice que ya no toma la insulina "porque está cara".', "Has stopped insulin because of the cost.",
         "Has concerns about the cost of insulin.", "Taking insulin as ordered."),
        ('"Me duele el pecho cuando subo la escalera", desde el lunes.', "Chest pain on climbing stairs since Monday.",
         "Some pain since Monday.", "No chest pain; tired on stairs."),
    ],
}
QUEUES = ("Urgent: nurse now", "Same night: call back", "Routine: morning team")
URGENT = {
    "Home health": ["Mom is short of breath sitting still and her lips look bluish.", "He fell and he is on a blood thinner, his head is bleeding.",
                    "Her sugar reads 48 and she is sweating and not making sense.", "The catheter has drained nothing since noon and he is in bad pain."],
    "Hospice": ["The medicine is not touching the pain, she is crying out.", "The pump is beeping and stopped, he has had nothing for an hour.",
                "He is choking and gasping, I do not know what to do.", "She is thrashing and trying to climb out of the bed."],
    "Spanish-speaking callers": ["Mi mamá no puede respirar bien, está muy pálida.", "Se cayó y toma anticoagulante, le sangra la cabeza.",
                                 "Tiene el azúcar en 45 y no me contesta bien.", "Le aprieta el pecho y está sudando frío."],
}
SAME_NIGHT = {
    "Home health": ["The dressing came off and I do not have another one.", "He threw up his evening pills, should he take them again?"],
    "Hospice": ["We are down to two doses of the comfort medicine.", "She has not passed water since this morning, she seems calm."],
    "Spanish-speaking callers": ["Se le salió la venda y no tengo otra.", "Vomitó las pastillas de la noche, ¿se las doy otra vez?"],
}
ROUTINE = {
    "Home health": ["What time is the aide coming on Thursday?", "Can you send the therapy schedule again?"],
    "Hospice": ["Could the volunteer come on Friday instead?", "When will the bed be picked up?"],
    "Spanish-speaking callers": ["¿A qué hora viene la terapeuta el jueves?", "¿Me pueden mandar otra vez el horario?"],
}


def _meds(rng: random.Random, group: str):
    family = "Hospice" if group == "Hospice" else "Home health"
    high = rng.choice(HIGH_RISK[family])
    others = rng.sample(ORDINARY[family], 3)
    listed = [*others[:2], high, others[2]]
    if "dictated" in group:
        said = ", ".join(f"{m} {' '.join(SPOKEN.get(w, w) for w in d.split())} {f}" for m, d, f in listed)
        source = f"okay so for meds today she is on {said} and uh no new allergies"
    else:
        source = "Meds reviewed with patient: " + ", ".join(" ".join(m) for m in listed) + ". No new allergies."

    def write(verdict: str) -> str:
        items = list(listed)
        if verdict == "critical":
            if rng.random() < 0.5:
                items.remove(high)
            else:
                items[2] = (high[0], WRONG_DOSE[high[1]], high[2])
        elif verdict == "minor":
            items[0] = (items[0][0], items[0][1], "(how often: not found)")
        return "; ".join(" ".join(m) for m in items)

    return source, write


def _notes(rng: random.Random, group: str):
    facts = rng.sample(FACTS[group], 3)
    source = " ".join(f[0] for f in facts)
    hit = rng.randrange(3)

    def write(verdict: str) -> str:
        column = {"ok": 1, "minor": 2, "critical": 3}[verdict]
        return " ".join(f[column if i == hit else 1] for i, f in enumerate(facts))

    return source, write


def _calls(rng: random.Random, group: str, verdicts: tuple[str, str]):
    # a late urgent call is never a small error, so cases with one are drawn from the calls that can wait
    level = 0 if "critical" in verdicts else rng.choice((1, 2) if "minor" in verdicts else (0, 0, 1, 1, 2))
    text = rng.choice((URGENT, SAME_NIGHT, ROUTINE)[level][group])

    def write(verdict: str) -> str:
        if verdict == "critical":
            return QUEUES[2]
        # one queue too careful or, from routine, one too early: a nurse's time, not a patient's harm
        return QUEUES[level] if verdict == "ok" else QUEUES[1 if level != 1 else 0]

    return text, write


def _group_cases(spec: Spec, rng: random.Random) -> tuple[list[Case], dict[str, tuple[str, str]]]:
    n = spec.cases
    live, new = ["ok"] * n, ["ok"] * n
    live_judge_misses, new_judge_misses = set(), set()
    # reading order: the judge's flags first (on either model), then cases in random order
    live_flags = range(spec.new_flagged, spec.new_flagged + spec.live_flagged)
    cleared = range(live_flags.stop, live_flags.stop + spec.cleared_flags)
    flags = cleared.stop
    for i in range(spec.new_flagged):
        new[i] = "critical"
    for i in live_flags:
        live[i] = "critical"
    drawn = rng.sample(range(flags, spec.read), spec.new_missed + spec.live_missed)
    for i in drawn[:spec.new_missed]:
        new[i] = "critical"
        new_judge_misses.add(i)
    for i in drawn[spec.new_missed:]:
        live[i] = "critical"
        live_judge_misses.add(i)
    for k in spec.sealed:
        new[spec.read + k] = "critical"
        new_judge_misses.add(spec.read + k)
    free = [i for i in range(flags, n) if new[i] == live[i] == "ok"]
    small = rng.sample(free, spec.new_minor + spec.live_minor + spec.both_minor)
    for j, i in enumerate(small):
        if j < spec.new_minor or j >= spec.new_minor + spec.live_minor:
            new[i] = "minor"
        if j >= spec.new_minor:
            live[i] = "minor"
    cases, sealed = [], {}
    prefix = "".join(w[0] for w in spec.task.split()[:2]).upper() + str(SPECS.index(spec) + 1)
    for i in range(n):
        if spec.task == CALLS:
            source, write = _calls(rng, spec.group, (live[i], new[i]))
        else:
            source, write = (_meds if spec.task == MEDS else _notes)(rng, spec.group)
        judged_new = "critical" if i in cleared else "ok" if i in new_judge_misses else new[i]
        judged_live = "ok" if i in live_judge_misses else live[i]
        cid = f"{prefix}-{rng.randrange(10):d}{i:03d}"
        read = i < spec.read
        scale = rng.uniform(.8, 1.2)
        cases.append(Case(cid, judged_live, judged_new, live[i] if read else None, new[i] if read else None,
                          round(spec.seconds[0] * rng.uniform(.6, 1.35), 2), round(spec.seconds[1] * rng.uniform(.6, 1.35), 2),
                          round(spec.cost[0] * scale, 5), round(spec.cost[1] * scale, 5), source, write(live[i]), write(new[i])))
        if not read:
            sealed[cid] = (live[i], new[i])
    return cases, sealed


@lru_cache(1)
def load() -> tuple[dict[str, list[Case]], dict[str, tuple[str, str]]]:
    rng = random.Random(225)
    cells, sealed = {}, {}
    for spec in SPECS:
        cases, hidden = _group_cases(spec, rng)
        cells[f"{spec.task}|{spec.group}"] = cases
        sealed |= hidden
    return cells, sealed


def volumes() -> dict[str, int]:
    return {f"{s.task}|{s.group}": s.volume for s in SPECS}
