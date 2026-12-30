"""Retrieval, an extractive answerer and the release gate. Everything here is computed, no model is called."""

import math
import re
from collections import Counter

STOP = set(
    "a an the and or of to in on at is are was be do does did i you your we our it its my me if so can how what when "
    "which who why where with for from by as that this there will get have has am much many about your".split()
)
MAX_DOCS, MAX_CHUNKS, MAX_QUESTIONS = 40, 400, 60


SAME = dict(x.split(":") for x in (
    "bring:return back:return cost:price charged:charge charges:charge fee:charge big:amount much:amount cancel:cancel "
    "cancellation:cancel cancelled:cancel petrol:fuel gas:fuel digger:excavator machine:tool replace:replacement "
    "discount:off shut:closed stolen:theft covered:cover covers:cover"
).split())


def words(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        if w in SAME:
            w = SAME[w]
        elif len(w) > 5 and w.endswith("ing"):
            w = w[:-3]
        elif len(w) > 4 and w.endswith("ed"):
            w = w[:-2]
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


def sentences(text: str) -> list[str]:
    return [s for s in (x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+", text)) if s]


def parse_docs(raw: str) -> list[tuple[str, str]]:
    docs, title, body = [], "", []
    for line in raw.splitlines() + ["# "]:
        if line.startswith("#"):
            if " ".join(body).strip():
                docs.append((title or f"Document {len(docs) + 1}", " ".join(body).strip()))
            title, body = line.lstrip("# ").strip()[:80], []
        elif line.strip():
            body.append(line.strip())
    if not docs:
        raise ValueError("documents: no text found. Start each document with a line such as '# Title'.")
    if len(docs) > MAX_DOCS:
        raise ValueError(f"documents: at most {MAX_DOCS} documents")
    return docs


def parse_questions(raw: str) -> list[tuple[str, str]]:
    out = []
    for n, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        q, sep, want = line.rpartition("|")
        if not sep or not q.strip() or not want.strip():
            raise ValueError(f"questions: line {n} must read 'question | words the answer must contain' or 'question | -'")
        out.append((q.strip(), "" if want.strip() == "-" else want.strip()))
    if not out:
        raise ValueError("questions: add at least one")
    if len(out) > MAX_QUESTIONS:
        raise ValueError(f"questions: at most {MAX_QUESTIONS}")
    return out


def chunk(docs: list[tuple[str, str]], size: int) -> list[dict]:
    chunks = []
    for title, body in docs:
        part: list[str] = []
        for s in sentences(body):
            if part and len(" ".join(part + [s]).split()) > size:
                chunks.append({"doc": title, "text": " ".join(part)})
                part = []
            part.append(s)
        if part:
            chunks.append({"doc": title, "text": " ".join(part)})
    if len(chunks) > MAX_CHUNKS:
        raise ValueError(f"documents: too long, {MAX_CHUNKS} passages at most")
    return chunks


def grams(text: str) -> Counter:
    c: Counter = Counter()
    for w in words(text):
        p = f" {w} "
        c.update(p[i : i + 3] for i in range(len(p) - 2))
    return c


class Index:
    def __init__(self, chunks: list[dict]):
        self.chunks = chunks
        self.terms = [Counter(words(c["doc"] + " " + c["text"])) for c in chunks]
        self.df = Counter(t for tf in self.terms for t in tf)
        self.avg = sum(sum(tf.values()) for tf in self.terms) / len(chunks)
        self.vecs = [self._unit(grams(c["doc"] + " " + c["text"])) for c in chunks]

    def idf(self, term: str) -> float:
        n = self.df.get(term, 0)
        return math.log(1 + (len(self.chunks) - n + 0.5) / (n + 0.5))

    @staticmethod
    def _unit(c: Counter) -> dict:
        norm = math.sqrt(sum(v * v for v in c.values())) or 1.0
        return {k: v / norm for k, v in c.items()}

    def bm25(self, q: str) -> list[float]:
        qt = set(words(q))
        out = []
        for tf in self.terms:
            length = sum(tf.values())
            out.append(sum(self.idf(t) * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * length / self.avg)) for t in qt if t in tf))
        return out

    def vector(self, q: str) -> list[float]:
        qv = self._unit(grams(q))
        return [sum(v * d.get(k, 0.0) for k, v in qv.items()) for d in self.vecs]

    def search(self, q: str, method: str, top_k: int, rerank: bool) -> list[dict]:
        lists = [self.bm25(q)] if method == "bm25" else [self.vector(q)] if method == "vector" else [self.bm25(q), self.vector(q)]
        score: dict[int, float] = {}
        for s in lists:
            for rank, i in enumerate(sorted(range(len(s)), key=lambda i: -s[i])):
                if s[i] > 0:
                    score[i] = score.get(i, 0.0) + 1 / (10 + rank)
        order = sorted(score, key=lambda i: (-score[i], i))
        if rerank:
            qt = set(words(q))

            def best(i):
                return max((sum(self.idf(t) for t in qt & set(words(s))) for s in sentences(self.chunks[i]["text"])), default=0)

            order = sorted(order[:12], key=lambda i: (-(best(i) + 4 * score[i]), i))
        return [self.chunks[i] for i in order[:top_k]]

    def answer(self, q: str, hits: list[dict], floor: float) -> tuple[str, str, float]:
        """(answer, source document, support). Support is the share of the question's term weight found beside the answer."""
        qt = set(words(q))
        total = sum(self.idf(t) for t in qt) or 1.0
        qg = self._unit(grams(q))
        best, pick = 0.0, None
        for rank, c in enumerate(hits):
            parts = sentences(c["text"])
            for n, s in enumerate(parts):
                st = set(words(c["doc"] + " " + s))
                cover = sum(self.idf(t) for t in qt & st) / total
                near = sum(v * self._unit(grams(s)).get(k, 0.0) for k, v in qg.items())
                value = cover + 0.5 * near - 0.02 * rank
                if value > best:
                    best, pick = value, (" ".join(parts[max(n - 1, 0) : n + 2]), c["doc"])
        if pick is None or best < floor:
            return "", "", round(best, 3)
        return pick[0], pick[1], round(best, 3)


def run(docs_raw: str, questions_raw: str, cfg: dict) -> dict:
    docs, questions = parse_docs(docs_raw), parse_questions(questions_raw)
    index = Index(chunk(docs, cfg["chunk_words"]))
    rows = []
    for q, want in questions:
        hits = index.search(q, cfg["method"], cfg["top_k"], cfg["rerank"])
        text, source, support = index.answer(q, hits, cfg["floor"])
        found = bool(want) and any(want.lower() in c["text"].lower() for c in hits)
        if not want:
            verdict = "pass" if not text else "made an answer up"
        elif not found:
            verdict = "passage not retrieved"
        elif not text:
            verdict = "refused though the passage was there"
        else:
            verdict = "pass" if want.lower() in text.lower() else "picked the wrong sentence"
        rows.append(
            {
                "question": q, "expect": want, "answer": text, "source": source, "support": support,
                "retrieved": found, "verdict": verdict, "passed": verdict == "pass",
                "tokens": math.ceil((len(q) + sum(len(c["text"]) for c in hits)) / 4) + 60,
                "passages": hits,
            }
        )
    ask = [r for r in rows if r["expect"]]
    none = [r for r in rows if not r["expect"]]

    def pct(part, whole):
        return round(100 * sum(part) / len(whole)) if whole else None

    tokens = sum(r["tokens"] for r in rows) / len(rows)
    return {
        "rows": rows,
        "passages": len(index.chunks),
        "metrics": {
            "retrieval": pct([r["retrieved"] for r in ask], ask),
            "answers": pct([r["passed"] for r in ask], ask),
            "refusals": pct([r["passed"] for r in none], none),
            "tokens": round(tokens),
            "cost_per_1000": round((tokens * cfg["price_in"] + 120 * cfg["price_out"]) / 1000, 2),
        },
    }


def gate(live: dict, new: dict, minimum: dict) -> dict:
    reasons = []
    for key, label in (("retrieval", "Retrieval"), ("answers", "Correct answers"), ("refusals", "Correct refusals")):
        value = new["metrics"][key]
        if value is not None and value < minimum[key]:
            reasons.append(f"{label} {value}% is under the minimum of {minimum[key]}%.")
    broke = [n["question"] for o, n in zip(live["rows"], new["rows"], strict=True) if o["passed"] and not n["passed"]]
    fixed = [n["question"] for o, n in zip(live["rows"], new["rows"], strict=True) if n["passed"] and not o["passed"]]
    if broke:
        reasons.append(f"{len(broke)} question(s) that work today would stop working.")
    return {"ship": not reasons, "reasons": reasons, "broke": broke, "fixed": fixed}


def grounding(reply: str, passages: list[dict]) -> list[dict]:
    """A sentence is supported when every number in it, and most of its terms, appear in one passage."""
    out = []
    for s in sentences(re.sub(r"\[\d+\]", "", reply))[:12]:
        terms, numbers = set(words(s)), set(re.findall(r"\d+", s))
        if not terms:
            continue
        best, where, missing = 0.0, 0, sorted(numbers)
        for n, c in enumerate(passages, 1):
            text = c["doc"] + " " + c["text"]
            share = len(terms & set(words(text))) / len(terms)
            gone = sorted(numbers - set(re.findall(r"\d+", text)))
            if (not gone, share) > (not missing, best):
                best, where, missing = share, n, gone
        ok = best >= 0.6 and not missing
        why = "" if ok else "most of its words are not in any passage"
        if missing:
            why = f"number {', '.join(missing)} is not in the passage"
        out.append({"sentence": s, "supported": ok, "passage": where if ok else 0, "why": why})
    return out
