"""Person-level splits: nobody in the test set appears in training."""

import numpy as np

from .signal import features, sequence
from .synth import CAMERAS, person, window

TRAIN_PEOPLE = range(0, 120)
VAL_PEOPLE = range(120, 144)
TEST_PEOPLE = range(144, 174)


def labelled(people: range, per_person: int, cameras: tuple[str, ...] = tuple(CAMERAS)):
    """Returns sequences (N, C, T), features (N, F), labels (N,) and one metadata dict per window."""
    seqs, feats, labels, meta = [], [], [], []
    for pid in people:
        p = person(pid)
        r = np.random.default_rng([17, pid])
        for i in range(per_person):
            level = float(r.uniform(0, 1))
            cam = cameras[i % len(cameras)]
            raw = window(p, level, cam, 1000 + i)
            seqs.append(sequence(raw))
            feats.append(features(raw))
            labels.append(int(level > 0.5))
            meta.append({"pid": pid, "age": p.age, "glasses": "yes" if p.glasses else "no", "camera": cam})
    return np.stack(seqs), np.stack(feats), np.array(labels), meta
