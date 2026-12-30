import math
import re
import time
import zlib
from collections import Counter

from .corpus import DOCS, FACTS, MARKET, UPDATE

MODES = ("keyword", "vector", "hybrid")
STOP = set("a an the is are do does did of on in to for my i it its what when how which who and or be can may with by from that this at am any there will ever much many long often".split())  # noqa: SIM905
# Query rewriting for the second search, used only when the first one finds too little.
REWRITE = {"fee": "charge cost", "sending": "transfer", "payment": "transfer", "irreversible": "final", "stake": "lock validators", "coins": "supply units",
           "borrow": "loan exceed", "maximum": "exceed", "lose": "liquidated", "earn": "bonus liquidator", "protected": "insured", "pieces": "shards split", "kick": "removed operator",
           "sell": "locked released", "approvals": "signatures guardians", "delay": "wait", "rate": "call minute", "limit": "call times"}
MIN_COVER = 0.34
ENOUGH = 0.6
DRIFT_POINTS = 5
DRIFT_LOST = 2


def stem(word):
    return re.sub(r"(ing|ed|es|s)$", "", word) if len(word) > 4 else word


def words(text):
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def vector(text):
    v = Counter()
    for w in words(text):
        padded = f"#{w}#"
        for i in range(len(padded) - 2):
            v[zlib.crc32(padded[i:i + 3].encode()) % 512] += 1
    n = math.sqrt(sum(x * x for x in v.values())) or 1
    return {k: x / n for k, x in v.items()}


class Index:
    def __init__(self, version=1, size=2):
        self.docs = DOCS | UPDATE if version == 2 else dict(DOCS)
        self.chunks = []
        for doc, (title, sentences) in self.docs.items():
            for start in range(0, len(sentences), size):
                part = sentences[start:start + size]
                text = " ".join(part)
                self.chunks.append({"id": f"{doc}#{start // size + 1}", "doc": doc, "title": title, "sentences": part, "first": start,
                                    "tokens": Counter(words(f"{title} {text}")), "vector": vector(f"{title} {text}")})
        self.df = Counter(t for c in self.chunks for t in c["tokens"])
        self.avg = sum(sum(c["tokens"].values()) for c in self.chunks) / len(self.chunks)

    def idf(self, term):
        return math.log(1 + (len(self.chunks) - self.df[term] + 0.5) / (self.df[term] + 0.5))

    def bm25(self, terms, chunk):
        length = sum(chunk["tokens"].values())
        return sum(self.idf(t) * chunk["tokens"][t] * 2.2 / (chunk["tokens"][t] + 1.2 * (0.25 + 0.75 * length / self.avg)) for t in set(terms) if t in chunk["tokens"])

    def search(self, query, mode="hybrid", k=3):
        terms, q = words(query), vector(query)
        keyword = [(self.bm25(terms, c), i) for i, c in enumerate(self.chunks)]
        dense = [(sum(v * c["vector"].get(key, 0) for key, v in q.items()), i) for i, c in enumerate(self.chunks)]
        ranks = []
        for scores in ([keyword] if mode == "keyword" else [dense] if mode == "vector" else [keyword, dense]):
            ranks.append({i: r for r, (s, i) in enumerate(sorted(scores, key=lambda x: (-x[0], x[1]))) if s > 0})
        fused = Counter()
        for rank in ranks:
            for i, r in rank.items():
                fused[i] += 1 / (60 + r)
        return [self.chunks[i] for i, _ in sorted(fused.items(), key=lambda x: (-x[1], x[0]))[:k]]

    def best_sentence(self, question, query, chunks):
        """Share of the question's telling words a sentence holds; document titles (the product names) do not count."""
        titles = {w for c in self.chunks for w in words(c["title"])}
        same = {}
        for raw in re.findall(r"[a-z0-9]+", question.lower()):
            for t in words(raw):
                if t not in titles:
                    same[t] = {t} | set(words(REWRITE.get(raw, "") if query != question else ""))
        total = sum(self.idf(t) for t in same) or 1
        best = (0.0, None, 0)
        for c in chunks:
            for n, sentence in enumerate(c["sentences"]):
                named = set(words(question)) & set(words(c["title"]))
                here = set(words(sentence))
                cover = sum(self.idf(t) for t, alike in same.items() if alike & here) / total
                score = cover + 0.1 * bool(named)
                if cover and score > best[0] + 0.1 * bool(best[1] and set(words(question)) & set(words(best[1]["title"]))):
                    best = (cover, c, n)
        return best


def rewrite(query):
    return " ".join([query] + [REWRITE[w] for w in re.findall(r"[a-z]+", query.lower()) if w in REWRITE])


def plan(question):
    parts = [p.strip(" ?.,") for p in re.split(r"\?|;|,? and (?=what|how|when|is|are|which|does|do)\b", question, flags=re.I)]
    return [p for p in parts if words(p)][:4]


def answer(question, version=1, size=2):
    started = time.perf_counter()
    index = Index(version, size)
    steps, claims, sent = [], [], 0
    parts = plan(question)
    steps.append({"thought": f"The question has {len(parts)} part(s). Answer each from a source, or say there is none."})
    for part in parts:
        token = next((s for s, (name, _, _) in MARKET.items() if re.search(rf"\b({s}|{name})\b", part, re.I)), None)
        if token and re.search(r"\b(price(?! feed)|volume|worth|trading)\b", part, re.I):
            name, price, volume = MARKET[token]
            steps.append({"thought": "A market number comes from the table, not from the documents.", "action": f"market_table({token})",
                          "observation": f"price ${price}, daily volume ${volume}m"})
            claims.append({"part": part, "text": f"{name} ({token}): price ${price}, daily volume ${volume} million.", "source": "market table (made-up figures)", "grounded": True})
            continue
        query, found = part, (0.0, None, 0)
        for attempt in (1, 2):
            hits = index.search(query)
            sent += sum(len(" ".join(c["sentences"])) for c in hits)
            candidate = index.best_sentence(part, query, hits)
            found = candidate if candidate[0] > found[0] else found
            steps.append({"thought": "Search the documents." if attempt == 1 else "Too few of the question's words were found. Rewrite it in the documents' words and search again.",
                          "action": f"hybrid_search({query!r})", "observation": f"{', '.join(c['id'] for c in hits) or 'nothing'}; best sentence covers {candidate[0]:.0%}"})
            better = rewrite(part)
            if found[0] >= ENOUGH or better == part:
                break
            query = better
        cover, chunk, n = found
        if cover < MIN_COVER:
            claims.append({"part": part, "text": "No source in the documents answers this, so no answer is given.", "source": None, "grounded": False})
            continue
        doc_sentences = index.docs[chunk["doc"]][1]
        at = chunk["first"] + n
        claims.append({"part": part, "text": doc_sentences[at], "source": chunk["id"], "title": chunk["title"], "sentence": at,
                       "document": doc_sentences, "grounded": doc_sentences[at] in " ".join(chunk["sentences"])})
    tokens = (sent + len(question)) // 4
    return {"steps": steps, "claims": claims, "searches": sum("hybrid_search" in s.get("action", "") for s in steps),
            "context_tokens": tokens, "ms": round((time.perf_counter() - started) * 1000, 1)}


def evaluate(version=1, size=2):
    index = Index(version, size)
    rows, totals = [], {m: [0, 0] for m in MODES}
    for doc, n, plain, reworded in FACTS:
        gold = index.docs[doc][1][n]
        for kind, question in (("text wording", plain), ("own words", reworded)):
            row = {"question": question, "kind": kind, "expected": f"{doc}, sentence {n + 1}: {gold}"}
            for mode in MODES:
                hits = index.search(question, mode)
                at = next((r for r, c in enumerate(hits, 1) if c["doc"] == doc and c["first"] <= n < c["first"] + len(c["sentences"])), 0)
                row[mode] = at
                totals[mode][0] += at == 1
                totals[mode][1] += at > 0
            row["got"] = index.search(question)[0]["id"]
            rows.append(row)
    return {"questions": len(rows), "rows": rows,
            "rates": {m: {"first": round(100 * a / len(rows)), "top3": round(100 * b / len(rows))} for m, (a, b) in totals.items()}}


def drift(size=2):
    before, after = evaluate(1, size), evaluate(2, size)
    drop = before["rates"]["hybrid"]["first"] - after["rates"]["hybrid"]["first"]
    lost = [{"question": a["question"], "expected": a["expected"], "now_first": a["got"]}
            for b, a in zip(before["rows"], after["rows"], strict=True) if b["hybrid"] == 1 and a["hybrid"] != 1]
    return {"before": before["rates"]["hybrid"], "after": after["rates"]["hybrid"], "drop": drop, "alarm": drop > DRIFT_POINTS or len(lost) >= DRIFT_LOST, "lost": lost}
