import re
import zlib

import numpy as np

DIM = 1024


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def vector(text: str) -> np.ndarray:
    """Hashed words and character trigrams; trigrams survive scan errors that break whole words."""
    v = np.zeros(DIM, dtype=np.float32)
    for word in tokens(text):
        if word.isdigit():
            continue
        padded = f"#{word}#"
        for gram in [word] + [padded[i:i + 3] for i in range(len(padded) - 2)]:
            v[zlib.crc32(gram.encode()) % DIM] += 1.0
    norm = float(np.linalg.norm(v))
    return v / norm if norm else v
