"""The plain word method (BM25 over post texts), used when the embedding model is not there."""

import math
import re
from collections import Counter

STOP = set(
    "a an and are as at be been but by can creator creators do does for from get has have how i in into is it its my "
    "of on or our out people post posts should so than that the their them they this to up want we what when who "
    "with without you your about".split()
)


def tokens(text: str) -> list[str]:
    found = []
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in STOP:
            continue
        for ending in ("ing", "ers", "er", "es", "s"):
            if word.endswith(ending) and len(word) - len(ending) >= 3:
                word = word[: -len(ending)]
                break
        found.append(word)
    return found


class Index:
    def __init__(self, texts: dict[int, str]) -> None:
        self.docs = {key: Counter(tokens(text)) for key, text in texts.items()}
        self.length = sum(sum(d.values()) for d in self.docs.values()) / max(1, len(self.docs))
        self.seen = Counter(word for d in self.docs.values() for word in d)

    def scores(self, query: str) -> dict[int, float]:
        wanted = set(tokens(query))
        total = len(self.docs)
        out = {}
        for key, doc in self.docs.items():
            size = sum(doc.values())
            score = 0.0
            for word in wanted & doc.keys():
                rare = math.log(1 + (total - self.seen[word] + 0.5) / (self.seen[word] + 0.5))
                score += rare * doc[word] * 2.2 / (doc[word] + 1.2 * (0.25 + 0.75 * size / self.length))
            out[key] = score
        return out
