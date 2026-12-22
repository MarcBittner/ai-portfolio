"""Intent classifier: TF-IDF over words and character trigrams, scored by similarity to each training utterance."""
import math
import re
from collections import Counter

from .design import INTENTS

THRESHOLD = 0.22
MARGIN = 0.05
STOP = {"i", "a", "an", "the", "my", "me", "is", "to", "of", "on", "can", "we", "you", "am", "do", "it", "for", "at", "and", "this", "have", "want"}


def features(text: str) -> Counter:
    words = [w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP]
    grams = [f"#{w}#"[i:i + 3] for w in words for i in range(len(w))]
    return Counter(words * 2 + [g for g in grams if len(g) == 3])


class Classifier:
    def __init__(self, intents: dict = INTENTS):
        docs = [(name, features(u)) for name, spec in intents.items() for u in spec["train"]]
        df = Counter(f for _, c in docs for f in c)
        self.idf = {f: math.log((1 + len(docs)) / (1 + n)) + 1 for f, n in df.items()}
        self.docs = [(name, self._vector(c)) for name, c in docs]

    def _vector(self, counts: Counter) -> dict:
        vec = {f: n * self.idf.get(f, 0.0) for f, n in counts.items()}
        norm = math.sqrt(math.fsum(v * v for v in vec.values())) or 1.0
        return {f: v / norm for f, v in vec.items()}

    def rank(self, text: str) -> list[tuple[str, float]]:
        q = self._vector(features(text))
        best: dict[str, float] = {}
        for name, doc in self.docs:
            score = math.fsum(v * doc.get(f, 0.0) for f, v in q.items())
            best[name] = max(best.get(name, 0.0), score)
        return sorted(((n, round(s, 3)) for n, s in best.items()), key=lambda x: -x[1])


CLASSIFIER = Classifier()


def evaluate() -> dict:
    rows, per = [], {}
    for name, spec in INTENTS.items():
        right = 0
        for utterance in spec["test"]:
            top, score = CLASSIFIER.rank(utterance)[0]
            got = top if score >= THRESHOLD else "none"
            right += got == name
            if got != name:
                rows.append({"utterance": utterance, "expected": name, "got": got, "score": score})
        per[name] = {"correct": right, "total": len(spec["test"])}
    return {"per_intent": per, "misses": rows, "correct": sum(p["correct"] for p in per.values()), "total": sum(p["total"] for p in per.values())}
