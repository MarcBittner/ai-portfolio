"""Vector search over sections. Vectors are TF-IDF word weights, so it runs without a model."""
import re

import numpy as np

STOP = set("a an and are as at be before by can could did do does for from had has have how i if in into is it its just may "
           "me must my need no not of on or our she he her his so than that the their them then they this to up us was we "
           "were what when which who will with would you your after about there any new get gets agency family families "
           "tenant person month years year days day enough much many long".split())
SAME = {"bank": "asset", "saving": "asset", "certify": "statement", "sign": "statement", "signed": "statement",
        "landlord": "owner", "waitlist": "waiting", "applicant": "application", "fix": "repair",
        "fixed": "repair", "appeal": "hearing", "paycheck": "pay", "wage": "income",
        "cost": "expense", "file": "record", "fast": "within", "quickly": "within"}


def words(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z]+", text.lower()):
        if w in STOP or len(w) < 3:
            continue
        if w.endswith("ies"):
            w = w[:-3] + "y"
        elif w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(SAME.get(w, w))
    return out


class Index:
    def __init__(self, texts: list[str]):
        docs = [words(t) for t in texts]
        self.vocab = {w: i for i, w in enumerate(sorted({w for d in docs for w in d}))}
        counts = np.array([self._count(d) for d in docs]).reshape(len(docs), len(self.vocab))
        self.idf = np.log((1 + len(docs)) / (1 + (counts > 0).sum(0))) + 1
        self.rows = self._unit(np.sqrt(counts) * self.idf)

    def _count(self, doc: list[str]) -> np.ndarray:
        out = np.zeros(len(self.vocab))
        for w in doc:
            if w in self.vocab:
                out[self.vocab[w]] += 1
        return out

    @staticmethod
    def _unit(m: np.ndarray) -> np.ndarray:
        n = np.linalg.norm(m, axis=-1, keepdims=True)
        return m / np.where(n == 0, 1, n)

    def scores(self, question: str) -> np.ndarray:
        asked = words(question)
        q = self._count(asked) * self.idf
        # A word no section uses weighs as the rarest word would, so an off-topic question scores low.
        unknown = len({w for w in asked if w not in self.vocab}) * (np.log(1 + len(self.rows)) + 1) ** 2
        length = np.sqrt((q**2).sum() + unknown)
        return self.rows @ q / (length or 1)
