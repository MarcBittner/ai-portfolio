"""Synthetic outpatient cohort: clinician scales, wearables, voice samples, medication changes, acute events."""

import numpy as np

DIAGNOSES = {
    "schizophrenia": ("BPRS", 0.26),
    "schizoaffective disorder": ("BPRS", 0.20),
    "bipolar I": ("MADRS", 0.24),
    "treatment-resistant depression": ("MADRS", 0.30),
}
WEEKS = 26
PATTERNS = ("early response", "slow response", "partial response", "non-response", "relapse after response")
_SHARE = (0.24, 0.20, 0.22, 0.20, 0.14)


def trajectory(pattern, t):
    if pattern == 0:
        return 1 - 0.65 * (1 - np.exp(-t / 4))
    if pattern == 1:
        return 1 - 0.60 / (1 + np.exp(-(t - 13) / 3))
    if pattern == 2:
        return 1 - 0.32 * (1 - np.exp(-t / 7))
    if pattern == 3:
        return 1 - 0.06 * (1 - np.exp(-t / 8))
    return 1 - 0.62 * (1 - np.exp(-t / 4)) + 0.55 / (1 + np.exp(-(t - 18) / 1.5))


AUGMENTATION_SIZE = 0.14


def augmented_curve(curve, t):
    return curve - AUGMENTATION_SIZE * (1 - np.exp(-t / 5))


def generate(n=1800, seed=7):
    rng = np.random.default_rng(seed)
    names = list(DIAGNOSES)
    patients, visits, wearable, voice, events, counterfactual = [], [], [], [], [], []
    t = np.arange(WEEKS)
    for pid in range(n):
        dx = names[rng.choice(len(names), p=[v[1] for v in DIAGNOSES.values()])]
        scale = DIAGNOSES[dx][0]
        base = float(np.clip(rng.normal(58 if scale == "BPRS" else 32, 7 if scale == "BPRS" else 5), 24, 80))
        failed = int(rng.integers(2, 5)) if dx == "treatment-resistant depression" else int(rng.integers(0, 3))
        weight = np.array(_SHARE) * np.array([1, 1, 1, 1 + 0.45 * failed, 1])
        pattern = int(rng.choice(5, p=weight / weight.sum()))
        # Confounding by indication: sicker patients are more likely to get the augmentation.
        augmented = int(rng.random() < 1 / (1 + np.exp(-(1.1 * failed + 0.12 * (base - np.mean([58, 32]) - (13 if scale == "BPRS" else -13)) - 2.0))))
        curve = trajectory(pattern, t)
        both = (curve, augmented_curve(curve, t))
        curve = both[augmented]
        noise = np.zeros(WEEKS)
        for w in range(1, WEEKS):
            noise[w] = 0.6 * noise[w - 1] + rng.normal(0, 0.05)
        severity = np.clip(curve * (1 + noise), 0.15, 1.6)
        other = np.clip(both[1 - augmented] * (1 + noise), 0.15, 1.6)
        # Ground truth only the simulator can know: the same visits and errors under each arm.
        arms = ({}, {})
        habit = rng.beta(7, 2)
        sleep0, steps0 = rng.normal(7.0, 0.7), rng.normal(5600, 1400)
        rate0, pause0 = rng.normal(150, 18), rng.normal(0.22, 0.05)
        patients.append((pid, dx, scale, failed, augmented, pattern))
        had_event = 0
        # A destabilisation shows in sleep a week or two before the event and not on the clinician scale.
        prodrome = np.zeros(WEEKS)
        for start in np.flatnonzero(rng.random(WEEKS) < 0.012 + 0.02 * np.clip(severity - 0.7, 0, None)):
            prodrome[start : start + 4] = 1
        for w in range(WEEKS):
            s = severity[w]
            # Sleep falls a few weeks before symptoms show on the scale: the wearable leads.
            ahead = severity[min(w + 3, WEEKS - 1)]
            visit_due = w % 2 == 0
            if visit_due and (w == 0 or rng.random() > 0.08 + 0.18 * max(s - 0.8, 0)):
                error = rng.normal(0, 2.0)
                score = round(float(base * s + error), 1)
                visits.append((pid, w, score))
                arms[augmented][w] = score
                arms[1 - augmented][w] = round(float(base * other[w] + error), 1)
            worn = int(rng.binomial(7, np.clip(habit - 0.25 * max(s - 0.8, 0), 0.05, 0.99)))
            if worn:
                wearable.append((
                    pid, w, worn,
                    round(float(sleep0 - 1.7 * (ahead - 0.6) - 1.3 * prodrome[w] + rng.normal(0, 0.45 / np.sqrt(worn / 3))), 2),
                    round(float(0.35 + 0.9 * max(ahead - 0.5, 0) + 0.7 * prodrome[w] + abs(rng.normal(0, 0.25))), 2),
                    int(max(steps0 - 1700 * (s - 0.6) + rng.normal(0, 700), 300)),
                ))
            if rng.random() < habit * 0.6:
                voice.append((
                    pid, w,
                    round(float(rate0 - 9 * (s - 0.6) + rng.normal(0, 14)), 1),
                    round(float(np.clip(pause0 + 0.02 * (s - 0.6) + rng.normal(0, 0.05), 0.02, 0.7)), 3),
                ))
            hazard = 1 / (1 + np.exp(-(5.2 * (severity[min(w + 2, WEEKS - 1)] - 1.0) + 0.25 * failed + 0.9 * had_event + 2.6 * prodrome[max(w - 2, 0)] - 4.3)))
            if w >= 2 and rng.random() < hazard:
                events.append((pid, w, "emergency visit" if rng.random() < 0.55 else "psychiatric admission"))
                had_event = 1
        counterfactual.append((scale, *arms))
    return {"patients": patients, "visits": visits, "wearable_week": wearable, "voice_week": voice, "events": events, "counterfactual": counterfactual}
