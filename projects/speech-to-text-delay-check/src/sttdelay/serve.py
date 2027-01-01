"""One moment of speech: several people finish a sentence, and their clips are written down."""

import random


def arrival_offsets(speakers, seed, spread_s):
    """When each speaker finishes, in seconds after the first one. Made-up, and fixed by the seed."""
    rng = random.Random(seed)
    raw = [rng.uniform(0, spread_s) for _ in range(speakers)]
    return [round(x - min(raw), 6) for x in raw]


def serve_moment(items, offsets, transcribe, batched, now, sleep):
    """Returns each item's text and its delay: from the speaker's finish to the text being ready."""
    start = now()
    arrivals = [start + o for o in offsets]

    def wait_until(t):
        while (left := t - now()) > 0:
            sleep(left)

    order = sorted(range(len(items)), key=lambda i: offsets[i])
    texts, delays = [None] * len(items), [0.0] * len(items)
    for group in ([order] if batched else [[i] for i in order]):
        wait_until(max(arrivals[i] for i in group))
        out = transcribe([items[i] for i in group])
        done = now()
        for i, text in zip(group, out, strict=True):
            texts[i], delays[i] = text, done - arrivals[i]
    return texts, delays
