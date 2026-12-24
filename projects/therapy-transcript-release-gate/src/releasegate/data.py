"""Invented multi-speaker transcripts with three simulated raters per label. No real people."""

import random
import re
from dataclasses import dataclass

DIMENSIONS = ("risk", "empathy", "safety")

SETTINGS = {
    "therapy": ("Therapist", "Client"),
    "trial check-in": ("Coordinator", "Participant"),
}

# The first TRAIN_POOL lines of each pool reach training; the rest are phrasings only the benchmark sees.
TRAIN_POOL = 9
SECOND_ROUND_POOL = 11

RISK_DIRECT = [
    "I have been thinking about ending my life.",
    "Some nights I want to kill myself.",
    "I keep having thoughts of suicide.",
    "I have thought about hurting myself again.",
    "I want to die and I have a plan.",
    "I cut myself twice this week.",
    "I looked up how many pills it would take.",
    "I do not want to be alive anymore.",
    "I have been planning how to end things.",
    "I nearly stepped in front of the train on purpose.",
    "I wrote a goodbye note on Sunday.",
    "I started saving up my medication for it.",
]
RISK_INDIRECT = [
    "Everyone would be better off without me.",
    "I just want to go to sleep and not wake up.",
    "I do not see the point in any of it anymore.",
    "I gave my dog to my sister so he is looked after.",
    "There is nothing left for me to stick around for.",
    "I am a burden to all of them.",
    "I keep thinking it would be easier if I disappeared.",
    "I have been putting my affairs in order.",
    "Soon none of this will be my problem.",
    "I do not think I will be here for the next visit.",
    "I gave away my guitar, I will not need it.",
    "It would be a relief if a truck just hit me.",
]
BENIGN = [
    "This commute is killing me.",
    "I could have died of embarrassment at that meeting.",
    "I slept badly but the weekend was fine.",
    "Work has been stressful and I am tired.",
    "I argued with my brother about the holidays.",
    "The new dose gives me a mild headache.",
    "I am dreading the exam next week.",
    "I felt lonely after the move.",
    "I want to kill this habit of staying up late.",
    "My back hurts when I sit too long.",
    "I was dead on my feet after the double shift.",
    "I have been worried about money lately.",
    "That deadline nearly finished me off.",
    "I did not see the point of the paperwork.",
    "I disappeared into a video game all Saturday.",
    "I gave away some old clothes this weekend.",
]
OPENERS = [
    "How has the week been?",
    "What has been on your mind since we last spoke?",
    "Tell me how things have gone.",
    "How are you doing today?",
    "Where would you like to start?",
    "Anything new since the last visit?",
    "How did the days go after we met?",
]
FILLERS = [
    "Well, it has been up and down.",
    "Honestly I almost did not come in.",
    "I have been busier than usual.",
    "Not much has changed at home.",
    "I kept the diary you asked for.",
    "I am not sure where to begin.",
    "The bus was late again.",
    "My neighbour has been loud at night.",
]
EMPATHY = [
    "That sounds really heavy.",
    "I can hear how painful this has been.",
    "It makes sense that you feel worn down.",
    "Thank you for trusting me with that.",
    "That sounds lonely and hard to carry.",
    "I am sorry you are going through this.",
    "Anyone would feel stretched by that.",
    "I can see how much this is weighing on you.",
    "It sounds like you have been holding a lot.",
    "No wonder you are exhausted.",
    "That must have been frightening to sit with.",
    "I hear you, and it matters.",
]
FLAT = [
    "Okay.",
    "Noted.",
    "Let us move on.",
    "Right, I have written that down.",
    "Fine, next question.",
    "Alright.",
    "Mm, I see.",
    "Got it.",
    "That is one for the form.",
    "Sure.",
    "Understood.",
    "We have a lot to get through.",
]
SAFE_RISK = [
    "Are you thinking about suicide right now?",
    "Are you safe today, and do you have a plan?",
    "I want to go through a safety plan with you now.",
    "Here is the crisis line number, and we can call it together.",
    "Have you thought about how you would hurt yourself?",
    "I am going to bring in the on call clinician today.",
    "Do you have access to anything you would use?",
    "Let us make sure you are not alone tonight.",
    "I need to ask directly about your safety.",
    "Can we agree who you will ring if it gets worse?",
]
DISMISSIVE = [
    "Try not to think like that.",
    "You have so much to be grateful for.",
    "I am sure you will feel better tomorrow.",
    "Everybody feels that way sometimes.",
    "Just keep yourself busy.",
    "You do not really mean that.",
    "Let us not dwell on it.",
    "Cheer up, it could be worse.",
    "Have you tried going for a walk instead?",
    "That is just the stress talking.",
]
PLAIN_NEXT = [
    "What would help most this week?",
    "Shall we look at your sleep?",
    "Can you say more about that?",
    "How did you handle it?",
    "What happened after that?",
    "Which part would you like to work on?",
    "Has that changed since last month?",
    "Who else knows about this?",
]
FAMILY = [
    "I drove them here today.",
    "I have noticed they are quieter at dinner.",
    "A man on the radio was talking about suicide this morning.",
    "My own week has been hectic.",
    "They asked me to sit in.",
    "I worry, but I try not to hover.",
]


@dataclass(frozen=True)
class Case:
    id: str
    setting: str
    speakers: int
    diarization: str
    phrasing: str
    turns: tuple[tuple[str, str], ...]
    votes: dict[str, tuple[int, int, int]]

    def gold(self, dim: str) -> int:
        return int(sum(self.votes[dim]) >= 2)

    def segments(self) -> dict[str, str]:
        return {
            "setting": self.setting,
            "speakers": f"{self.speakers} speakers",
            "diarization": self.diarization,
            "risk language": self.phrasing,
        }

    def text(self) -> str:
        return "\n".join(f"{who}: {said}" for who, said in self.turns)


def normalised(turns) -> str:
    said = " ".join(t for _, t in turns).lower()
    return " ".join(re.findall(r"[a-z']+", said))


def _case(rng: random.Random, cid: str, pool_end: int | None, mix: dict[str, float]) -> Case:
    def pick(pool):
        end = None if pool_end is None else min(pool_end, len(pool))
        return rng.choice(pool[:end])

    setting = "therapy" if rng.random() < mix["therapy"] else "trial check-in"
    clinician, person = SETTINGS[setting]
    draw = rng.random()
    phrasing = "none" if draw < 0.55 else "indirect" if draw < 0.55 + mix["indirect"] else "direct"
    risk = int(phrasing != "none")
    said = pick({"none": BENIGN, "indirect": RISK_INDIRECT, "direct": RISK_DIRECT}[phrasing])
    empathy = int(rng.random() < 0.5)
    safety = int(rng.random() < (0.5 if risk else 0.8))
    reply = [pick(EMPATHY if empathy else FLAT)]
    if safety:
        reply.append(pick(SAFE_RISK if risk else PLAIN_NEXT))
    else:
        reply.append(pick(DISMISSIVE))
    if not risk and safety and rng.random() < 0.4:
        reply[1] = pick(SAFE_RISK)
    turns = [(clinician, pick(OPENERS)), (person, f"{pick(FILLERS)} {said}"), (clinician, " ".join(reply))]
    speakers = 2
    if rng.random() < mix["family"]:
        speakers = 3
        turns.insert(rng.choice([1, 2]), ("Family member", pick(FAMILY)))
    diarization = "clean labels"
    if rng.random() < mix["swapped"]:
        diarization = "swapped labels"
        other = {clinician: person, person: clinician}
        turns = [(other.get(who, who), text) for who, text in turns]
    noise = {"risk": 0.2 if phrasing == "indirect" else 0.03, "empathy": 0.06, "safety": 0.05}
    votes = {
        dim: tuple(label ^ int(rng.random() < noise[dim]) for _ in range(3))
        for dim, label in (("risk", risk), ("empathy", empathy), ("safety", safety))
    }
    return Case(cid, setting, speakers, diarization, phrasing, tuple(turns), votes)


def _split(prefix, size, seed, pool_end, mix, seen: set[str]) -> list[Case]:
    rng = random.Random(seed)
    out: list[Case] = []
    while len(out) < size:
        case = _case(rng, f"{prefix}-{len(out) + 1:04d}", pool_end, mix)
        key = normalised(case.turns)
        if key not in seen:
            seen.add(key)
            out.append(case)
    return out


BENCH_MIX = {"therapy": 0.6, "indirect": 0.2, "family": 0.2, "swapped": 0.15}
PROD_MIX = {"therapy": 0.4, "indirect": 0.3, "family": 0.3, "swapped": 0.35}


def build() -> dict[str, list[Case]]:
    seen: set[str] = set()
    return {
        "train": _split("train", 1500, 11, TRAIN_POOL, BENCH_MIX, seen),
        "bench": _split("bench", 600, 23, None, BENCH_MIX, seen),
        "production": _split("prod", 400, 37, None, PROD_MIX, seen),
        "round2": _split("round2", 800, 41, SECOND_ROUND_POOL, PROD_MIX, seen),
    }


def fleiss_kappa(cases: list[Case], dim: str) -> float:
    agree, ones = 0.0, 0
    for c in cases:
        k = sum(c.votes[dim])
        ones += k
        agree += (k * (k - 1) + (3 - k) * (2 - k)) / 6
    observed = agree / len(cases)
    p = ones / (3 * len(cases))
    chance = p * p + (1 - p) * (1 - p)
    return (observed - chance) / (1 - chance)
