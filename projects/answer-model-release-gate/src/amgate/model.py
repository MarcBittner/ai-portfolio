"""A linear answer ranker over word-pair features, trained by pairwise SGD."""
import math
import random
import time

from amgate import data

CUES = ("when", "time", "day", "say", "said", "texted", "reply", "much", "cost", "pay", "charged", "spend", "write", "wrote", "reminder", "ask", "jot", "send", "word", "go", "leave", "remind", "what", "how", "which", "did")


def features(qw: list[str], doc: dict) -> list[str]:
    dw = doc["words"]
    out = [f"same:{w}" for w in set(qw) & set(dw)]
    out += ["overlap"] * len(set(qw) & set(dw))
    out += [f"cue:{w}|{doc['source']}" for w in qw if w in CUES]
    out += [f"pair:{w}|{doc['topic']}" for w in qw if w not in CUES]
    return out


def score(weights: dict, qw: list[str], doc: dict) -> float:
    return sum(weights.get(f, 0.0) for f in features(qw, doc))


def rank(weights: dict, qw: list[str]) -> list[tuple[float, int]]:
    return sorted(((score(weights, qw, d), d["id"]) for d in data.DOCS), key=lambda x: (-x[0], x[1]))


def train(start: dict, rows: list[dict], epochs: int = 3, lr: float = 0.25, seed: int = 5) -> tuple[dict, list[float]]:
    rng = random.Random(seed)
    w = dict(start)
    losses = []
    cache = {d["id"]: d for d in data.DOCS}
    for _ in range(epochs):
        total, count = 0.0, 0
        for row in rng.sample(rows, len(rows)):
            pos = cache[row["answer"]]
            hard = [i for _, i in rank(w, row["words"])[:4] if i != pos["id"]]
            for i in hard + rng.sample(range(len(data.DOCS)), 4):
                if i == pos["id"]:
                    continue
                fp, fn = features(row["words"], pos), features(row["words"], cache[i])
                margin = sum(w.get(f, 0.0) for f in fp) - sum(w.get(f, 0.0) for f in fn)
                g = 1 / (1 + math.exp(min(30.0, margin)))
                total += math.log1p(math.exp(-max(-30.0, margin)))
                count += 1
                for f in fp:
                    w[f] = w.get(f, 0.0) + lr * g
                for f in fn:
                    w[f] = w.get(f, 0.0) - lr * g
        losses.append(round(total / max(count, 1), 4))
    return {k: v for k, v in w.items() if v}, losses


def compress(weights: dict) -> dict:
    """Drop near-zero weights and round the rest to 8 bits."""
    top = max((abs(v) for v in weights.values()), default=1.0)
    step = top / 127
    return {k: round(v / step) * step for k, v in weights.items() if abs(v) >= 2 * step}


def size_kb(weights: dict, bits: int) -> float:
    return round(sum(len(k) + 1 + bits // 8 for k in weights) / 1024, 2)


def evaluate(weights: dict, rows: list[dict], bits: int = 64) -> dict:
    ndcg = mrr = hit = 0.0
    times, slices, misses = [], {s: [0, 0] for s in data.SOURCES}, []
    for row in rows:
        t0 = time.perf_counter()
        order = [i for _, i in rank(weights, row["words"])]
        times.append((time.perf_counter() - t0) * 1000)
        gains = [2 if i == row["answer"] else 1 if data.DOCS[i]["topic"] == row["topic"] else 0 for i in order[:5]]
        ideal = [2, 1, 1, 1, 0]
        ndcg += sum(g / math.log2(n + 2) for n, g in enumerate(gains)) / sum(g / math.log2(n + 2) for n, g in enumerate(ideal))
        mrr += 1 / (order.index(row["answer"]) + 1)
        ok = order[0] == row["answer"]
        hit += ok
        slices[row["source"]][0] += ok
        slices[row["source"]][1] += 1
        if not ok and len(misses) < 5:
            misses.append({"q": row["q"], "got": data.DOCS[order[0]]["text"], "want": data.DOCS[row["answer"]]["text"]})
    n = len(rows)
    times.sort()
    return {"ndcg5": round(ndcg / n, 3), "mrr": round(mrr / n, 3), "accuracy": round(hit / n, 3),
            "p95_ms": round(times[int(0.95 * (n - 1))], 2), "size_kb": size_kb(weights, bits),
            "slices": {s: round(a / b, 3) if b else None for s, (a, b) in slices.items()}, "misses": misses}
