"""Cutting documents into pieces and searching them. Everything here runs for real on the text it is given."""
import math
import re
import threading
from collections import Counter
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

from .models import Document, Question, Term

PIECE_WORDS = 60
OVERLAP_WORDS = 20
SECTION_WORDS = 170
VECTOR_SIZE = 24
MAX_PIECES = 1100
building = threading.Lock()  # the one step that needs tens of megabytes; two at once would not fit

STOP = {
    "a", "an", "and", "any", "are", "as", "at", "be", "before", "by", "can", "could", "do", "does", "for", "from",
    "get", "go", "has", "have", "how", "i", "if", "in", "into", "is", "it", "its", "long", "many", "may", "me",
    "much", "must", "my", "of", "on", "or", "our", "should", "so", "than", "that", "the", "their", "them", "then",
    "there", "they", "this", "to", "up", "us", "was", "we", "what", "when", "where", "which", "who", "whom", "why",
    "will", "with", "would", "you", "your", "need", "needs", "take", "takes", "happens", "happen",
}


class TooManyPieces(ValueError):
    """More pieces than the container has memory to compare."""


@dataclass(frozen=True)
class Chunk:
    id: int
    doc: str
    text: str
    tokens: int


def flat(text: str) -> str:
    return " ".join(re.sub(r"[|*#]+|-{3,}", " ", text).split()).lower()


def holds(text: str, fact: str) -> bool:
    """The fact as a whole value: "45 days" is not in "145 days", and "$38" is not in "$385"."""
    want = flat(fact)
    return bool(want) and re.search(rf"(?<!\w)(?<!\d[.,]){re.escape(want)}(?!\w)(?![.,]\d)", flat(text)) is not None


def stem(word: str) -> str:
    for end in ("ing", "ed", "es", "s"):
        if word.endswith(end) and len(word) - len(end) >= 4 and not word.endswith("ss"):
            word = word[: -len(end)]
            break
    return word[:-1] if word.endswith("e") and len(word) > 4 else word


def terms(text: str) -> list[str]:
    words = re.findall(r"[a-z]+-?\d+[a-z0-9]*|[a-z]+|\d[\d,.]*\d|\d", text.lower())
    return [stem(w) for w in words if w not in STOP and (len(w) > 1 or w.isdigit())]


def cut(doc: Document, how: str) -> list[str]:
    if how == "sections":
        return _sections(doc)
    words = doc.text.split()
    step = PIECE_WORDS - (OVERLAP_WORDS if how == "overlap" else 0)
    pieces = []
    for start in range(0, len(words), step):
        pieces.append(" ".join(words[start:start + PIECE_WORDS]))
        if start + PIECE_WORDS >= len(words):
            break
    return pieces


def _sections(doc: Document) -> list[str]:
    """One piece per heading, with the document title on top. A long table is split by rows and keeps its header."""
    parts, heading, lines = [], "", []
    for line in [*doc.text.splitlines(), "#"]:
        if line.startswith("#"):
            if any(x.strip() for x in lines):
                parts.append((heading, lines))
            heading, lines = line.lstrip("# ").strip(), []
        else:
            lines.append(line)
    pieces = []
    for heading, lines in parts:
        top = f"{doc.title}. {heading}".strip()
        body, header = [], []
        for n, line in enumerate(lines):
            if not line.strip():
                continue
            if line.startswith("|") and n + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|?\s*$", lines[n + 1]):
                header = [line, lines[n + 1]]
            elif not line.startswith("|"):
                header = []
            # Only an over-long single line is cut inside; anything else moves whole to the next piece.
            for part in _by_words(line, SECTION_WORDS):
                if body and len(" ".join([*body, part]).split()) > SECTION_WORDS:
                    pieces.append("\n".join([top, *body]))
                    body = list(header) if part.startswith("|") else []
                body.append(part)
        pieces.append("\n".join([top, *body]))
    return pieces


def _by_words(line: str, size: int) -> list[str]:
    words = line.split()
    return [line] if len(words) <= size else [" ".join(words[i:i + size]) for i in range(0, len(words), size)]


class Index:
    """One way of cutting, searchable by meaning (vectors made from these documents) and by keyword (BM25)."""

    def __init__(self, documents: list[Document], how: str, glossary: list[Term]):
        texts = [(d.id, t) for d in documents for t in cut(d, how)]
        if len(texts) > MAX_PIECES:
            raise TooManyPieces(f"These documents fall into {len(texts):,} pieces. This desk compares at most "
                                f"{MAX_PIECES:,}. Join very short sections.")
        self.chunks = [Chunk(n, doc, t, math.ceil(len(t) / 4)) for n, (doc, t) in enumerate(texts)]
        self.glossary = glossary
        self.counts = [Counter(terms(c.text)) for c in self.chunks]
        self.sequences = [terms(c.text) for c in self.chunks]
        seen = Counter(w for c in self.counts for w in c)
        total = len(self.chunks)
        self.idf = {w: math.log(1 + (total - n + 0.5) / (n + 0.5)) for w, n in seen.items()}
        self.unknown_idf = math.log(1 + (total + 0.5) / 0.5)
        self.weights = [self._weights(count) for count in self.counts]
        with building:
            self._vectors()
        self.average = sum(map(len, self.sequences)) / max(1, total) or 1
        self._ranked: dict = {}
        self._covered: dict = {}
        self._scored: dict = {}

    def _weights(self, count: Counter) -> dict[str, float]:
        row = {w: (1 + math.log(n)) * self.idf[w] for w, n in count.items()}
        length = math.sqrt(sum(v * v for v in row.values())) or 1
        return {w: v / length for w, v in row.items()}

    def _vectors(self) -> None:
        """Truncated SVD of the piece-by-word table, taken from its piece-by-piece products.

        The full table of a large vocabulary does not fit in the container. The products do, and give the same vectors.
        """
        places: dict[str, list[tuple[int, float]]] = {}
        for row, weights in enumerate(self.weights):
            for w, v in weights.items():
                places.setdefault(w, []).append((row, v))
        self.places = {w: (np.array([r for r, _ in at]), np.array([v for _, v in at])) for w, at in places.items()}
        products = np.zeros((len(self.chunks), len(self.chunks)))
        for rows, values in self.places.values():
            for row, value in zip(rows, values, strict=True):
                products[row, rows] += value * values
        strength, sides = np.linalg.eigh(products)
        strength, sides = strength[::-1][:VECTOR_SIZE], sides[:, ::-1][:, :VECTOR_SIZE]
        real = strength > 1e-9
        lengths, sides = np.sqrt(strength[real]), sides[:, real]
        self.vectors = self._unit(sides * lengths)
        self.to_axes = (sides / lengths).T.copy()

    @staticmethod
    def _unit(m):
        return m / np.maximum(np.linalg.norm(m, axis=-1, keepdims=True), 1e-9)

    def words(self, question: Question, glossary: str) -> list[str]:
        found = terms(question.text)
        if glossary == "on":
            for t in self.glossary:
                if holds(question.text, t.says):
                    replaced = set(terms(t.says))
                    found = [w for w in found if w not in replaced] + terms(t.means)
        return list(dict.fromkeys(found))

    def rank(self, question: Question, search: str, glossary: str) -> list[Chunk]:
        """Every piece, best first."""
        key = (question.id, search, glossary)
        if key not in self._ranked:
            words = self.words(question, glossary)
            if search == "vector":
                order = self._order(self._by_meaning(words))
            elif search == "keyword":
                order = self._order(self._by_keyword(words))
            else:
                fused = [0.0] * len(self.chunks)
                for scores in (self._by_meaning(words), self._by_keyword(words)):
                    for place, n in enumerate(self._order(scores)):
                        fused[n] += 1 / (60 + place)
                order = self._order(fused)
            self._ranked[key] = [self.chunks[n] for n in order]
        return self._ranked[key]

    @staticmethod
    def _order(scores) -> list[int]:
        # Rounded, so that two machines with different maths libraries break ties the same way.
        return sorted(range(len(scores)), key=lambda n: (-round(float(scores[n]), 6), n))

    def _by_meaning(self, words):
        overlap = np.zeros(len(self.chunks))
        for w in words:
            if w in self.places:
                rows, values = self.places[w]
                overlap[rows] += values * self.idf[w]
        return self.vectors @ self._unit(self.to_axes @ overlap)

    def _by_keyword(self, words):
        scores = []
        for count, sequence in zip(self.counts, self.sequences, strict=True):
            weight = 1.5 * (0.25 + 0.75 * len(sequence) / self.average)
            scores.append(sum(self.idf[w] * count[w] * 2.5 / (count[w] + weight) for w in words if w in count))
        return scores

    def coverage(self, question: Question, glossary: str, chunk: Chunk) -> float:
        """How much of the question the piece speaks about, 0 to 1. Rare words weigh more."""
        key = (question.id, glossary, chunk.id)
        if key not in self._covered:
            words = self.words(question, glossary)
            weights = {w: self.idf.get(w, self.unknown_idf) for w in words}
            hit = sum(v for w, v in weights.items() if w in self.counts[chunk.id])
            self._covered[key] = hit / (sum(weights.values()) or 1)
        return self._covered[key]

    def rerank(self, question: Question, glossary: str, shortlist: list[Chunk]) -> list[Chunk]:
        """A second look at the shortlist: coverage, plus question words that stand close together."""

        def score(c: Chunk) -> float:
            key = (question.id, glossary, c.id)
            if key not in self._scored:
                words = set(self.words(question, glossary))
                places = [n for n, w in enumerate(self.sequences[c.id]) if w in words]
                near = sum(1 for a, b in pairwise(places) if b - a <= 3)
                self._scored[key] = round(self.coverage(question, glossary, c) + 0.05 * min(near, 4), 6)
            return self._scored[key]

        return sorted(shortlist, key=lambda c: -score(c))
