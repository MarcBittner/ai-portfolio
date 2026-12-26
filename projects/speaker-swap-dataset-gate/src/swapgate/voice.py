"""What the recording itself says about who speaks: a short voice profile per frame, compared between turns."""
import numpy as np

from .wav import RATE

FRAME, HOP = 320, 160
LOW_HZ, HIGH_HZ = 65, 400
BANDS, CEPSTRA = 24, 12


def _mel_bank():
    mel = np.linspace(2595 * np.log10(1 + 120 / 700), 2595 * np.log10(1 + 3700 / 700), BANDS + 2)
    edge = 700 * (10 ** (mel / 2595) - 1)
    freq = np.fft.rfftfreq(512, 1 / RATE)
    up = (freq - edge[:-2, None]) / (edge[1:-1] - edge[:-2])[:, None]
    down = (edge[2:, None] - freq) / (edge[2:] - edge[1:-1])[:, None]
    return np.maximum(0, np.minimum(up, down))


BANK = _mel_bank()
DCT = np.cos(np.pi * np.arange(1, CEPSTRA + 1)[:, None] * (np.arange(BANDS) + .5) / BANDS)


def frames(wave):
    """Per 20 ms hop: features (log pitch, then the spectrum's shape), and whether the frame is voiced speech."""
    count = 1 + (len(wave) - FRAME) // HOP
    pitch, shape, strength, level = [], [], [], []
    window = np.hanning(FRAME)
    # In slices, so that five minutes of sound stay small in memory.
    for at in range(0, count, 500):
        index = np.arange(at, min(at + 500, count))[:, None] * HOP + np.arange(FRAME)
        cut = wave[index]
        cut = cut - cut.mean(axis=1, keepdims=True)
        level.append((cut**2).mean(axis=1))
        power = np.abs(np.fft.rfft(cut * window, 512)) ** 2
        bands = np.log(power @ BANK.T + 1e-6)
        shape.append(bands @ DCT.T / BANDS)
        wide = np.abs(np.fft.rfft(cut * window, 1024)) ** 2
        auto = np.fft.irfft(wide)[:, : RATE // LOW_HZ + 2]
        auto = auto / (auto[:, :1] + 1e-9)
        ref = np.fft.irfft(np.abs(np.fft.rfft(window, 1024)) ** 2)[: auto.shape[1]]
        auto = auto / (ref / ref[0])
        first = RATE // HIGH_HZ
        span = auto[:, first: RATE // LOW_HZ]
        best = span.max(axis=1)
        # The first peak close to the best one: a later one is often the same voice an octave too low.
        peak = np.zeros_like(span, bool)
        peak[:, 1:-1] = (span[:, 1:-1] >= span[:, :-2]) & (span[:, 1:-1] >= span[:, 2:])
        good = peak & (span >= .88 * best[:, None])
        lag = np.where(good.any(axis=1), good.argmax(axis=1), span.argmax(axis=1)) + first
        pitch.append(RATE / lag)
        strength.append(best)
    pitch, strength, level = map(np.concatenate, (pitch, strength, level))
    loud = level > max(np.percentile(level, 95) * .02, 1e-7)
    features = np.column_stack([np.log2(pitch) * 1.0, np.concatenate(shape)])
    return features, loud & (strength > .5)


# Turn averages scatter more than frame averages would, because neighbouring frames repeat one sound: about four
# frames count as one. The floor covers the change of tone between two turns of the same person.
FRAMES_PER_FACT = 4
FLOOR = np.array([.08] + [.25] * CEPSTRA)
MIN_FRAMES = 25  # half a second of voiced speech
TYPICAL = 75
CLEAR = 5.0  # log likelihood ratio between the two voices below which a turn is not decided
NEITHER = 6.0  # this many typical deviations from both voices is somebody else


def _middle(part):
    return np.concatenate([[np.median(part[:, 0])], part[:, 1:].mean(axis=0)])


def _spread(frame_var, count):
    floor = np.concatenate([FLOOR[:1] ** 2, FLOOR[1:] ** 2 * frame_var[1:]])
    return frame_var * FRAMES_PER_FACT / count + floor


def _two_centres(points, weights, spread):
    """The two voices that explain the turns best. A turn far from both costs a fixed amount and moves neither,
    so a third person in the room cannot push the two main speakers together."""
    gap = ((points[:, None] - points[None]) ** 2 / spread[:, None]).sum(axis=2)
    seeds = []
    for a in range(len(points)):
        total = np.minimum(np.minimum(gap[:, a, None], gap[:, a + 1:]), NEITHER**2).sum(axis=0)
        seeds += [(float(t), a, a + 1 + k) for k, t in enumerate(total)]
    best = None
    for _, a, b in sorted(seeds)[:12]:
        centres, split = points[[a, b]], None
        for _ in range(20):
            cost = (((points[:, None] - centres) ** 2) / spread[:, None]).sum(axis=2)
            again = np.where(cost.min(axis=1) > NEITHER**2, 2, cost.argmin(axis=1))
            if split is not None and (again == split).all():
                break
            split = again
            centres = np.array([np.average(points[split == g], axis=0, weights=weights[split == g])
                                if (split == g).any() else centres[g] for g in (0, 1)])
        total = np.minimum(cost.min(axis=1), NEITHER**2).sum()
        if best is None or total < best[0]:
            best = (total, split, centres)
    return best[1], best[2]


def _change_inside(part, times, centres, frame_var):
    """The moment one turn passes from one voice to the other, when both sides are long and clear enough."""
    lean = ((part - centres[0]) ** 2 - (part - centres[1]) ** 2) / (frame_var * FRAMES_PER_FACT)
    total = np.concatenate([[0], np.cumsum(lean.sum(axis=1) / 2)])
    if len(part) < 2 * MIN_FRAMES:
        return None
    cut = np.arange(MIN_FRAMES, len(part) - MIN_FRAMES + 1)
    left, right = total[cut], total[-1] - total[cut]
    gain = np.minimum(np.abs(left), np.abs(right)) * (left * right < 0)
    top = int(gain.argmax())
    if gain[top] < 12:
        return None
    return float(times[cut[top]]), [int(left[top] > 0), int(right[top] > 0)]


def compare(features, voiced, spans):
    """Sorts the turns into two voices. It is given the times of the turns and never who the transcript names."""
    parts, times = [], []
    for start, end in spans:
        a = int(start * RATE / HOP)
        b = max(a, int(end * RATE / HOP) - 1)
        keep = np.flatnonzero(voiced[a:b]) + a
        parts.append(features[keep])
        times.append(keep * HOP / RATE)
    size = np.array([len(p) for p in parts])
    turns = [dict(voice=None, margin=0.0, why="short", split=None, speech=round(len(p) * HOP / RATE, 2),
                  hz=round(2 ** float(np.median(p[:, 0]))) if len(p) >= 5 else None) for p in parts]
    use = np.flatnonzero(size >= MIN_FRAMES)
    nothing = dict(separation=0.0, hz=[None, None], turns=turns)
    if len(use) < 4:
        return nothing
    points = np.array([_middle(parts[i]) for i in use])
    frame_var = np.mean([parts[i].var(axis=0) for i in use], axis=0) + 1e-6
    spread = np.array([_spread(frame_var, size[i]) for i in use])
    split, centres = _two_centres(points, size[use], spread)
    if min((split == 0).sum(), (split == 1).sum()) < 2:
        return nothing
    known = split[split < 2]
    if len(known) and known[0] == 1:
        split, centres = np.choose(split, [1, 0, 2]), centres[::-1]
    mixed = {i: _change_inside(parts[i], times[i], centres, frame_var) for i in use}
    for group in (0, 1):
        member = np.array([mixed[i] is None for i in use]) & (split == group)
        if member.any():
            centres[group] = np.median(points[member], axis=0)
    separation = float(np.sqrt(((centres[0] - centres[1]) ** 2 / _spread(frame_var, TYPICAL)).sum()))
    cost = ((points[:, None] - centres) ** 2 / spread[:, None]).sum(axis=2)
    for k, i in enumerate(use):
        near = int(cost[k, 1] < cost[k, 0])
        off = float(np.sqrt(cost[k, near]))
        turns[i].update(voice=near, margin=round(float(abs(cost[k, 0] - cost[k, 1]) / 2), 1), why="clear",
                        off=round(off, 1))
        if mixed[i] is not None:
            at = mixed[i][0]
            turns[i].update(voice=None, why="both", split=round(at, 2), sides=mixed[i][1])
        elif off > NEITHER:
            turns[i].update(voice=None, why="neither")
        elif turns[i]["margin"] < CLEAR:
            turns[i].update(why="unsure")
    return dict(separation=round(separation, 1), hz=[round(2 ** float(c[0])) for c in centres], turns=turns)
