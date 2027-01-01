"""Cuts one edition of the manual into passages and searches them with BM25."""

import math
import re
from collections import Counter

STOP = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for", "from", "how", "i", "if",
    "in", "is", "it", "its", "my", "of", "on", "one", "or", "should", "the", "this", "to", "we", "what",
    "when", "where", "which", "with", "you",
}


def words(text):
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w
            for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def cut_by_section(pages):
    return [{"text": f"[p. {r['page']}]\n{r['text']}", "pages": [r["page"]]} for r in pages]


def cut_by_length(pages, size, overlap=100):
    """Fixed windows over the whole manual, blind to where a section or a job begins."""
    stream, starts = "", []
    for r in pages:
        starts.append((len(stream), r["page"]))
        stream += f"[p. {r['page']}]\n{r['text']}\n"
    chunks = []
    for begin in range(0, len(stream), size - overlap):
        end = begin + size
        inside = [page for start, page in starts if begin < start < end]
        first = [page for start, page in starts if start <= begin][-1]
        # A window that starts part way down a page still has to say which page that is.
        head = "" if any(start == begin for start, _ in starts) else f"[p. {first}]\n"
        chunks.append({"text": head + stream[begin:end].strip(), "pages": [first, *inside]})
        if end >= len(stream):
            break
    return chunks


def attach_warnings(chunks, pages):
    """Puts a job's warning on every passage that holds any part of that job."""
    of_page = {r["page"]: r["procedure"] for r in pages}
    warnings = {}
    for r in pages:
        if r["procedure"] and r["warnings"]:
            warnings.setdefault(r["procedure"], []).append(r["warnings"])
    out = []
    for c in chunks:
        missing = [line for job in dict.fromkeys(of_page[p] for p in c["pages"])
                   for line in warnings.get(job, []) if line not in c["text"]]
        marker, rest = c["text"].split("\n", 1)
        out.append({**c, "text": "\n".join([marker, *missing, rest])})
    return out


def build(pages, chunking, size, attach):
    chunks = cut_by_section(pages) if chunking == "section" else cut_by_length(pages, size)
    return attach_warnings(chunks, pages) if attach else chunks


def search(chunks, question, top_k):
    docs = [Counter(words(c["text"])) for c in chunks]
    mean = sum(sum(d.values()) for d in docs) / len(docs)
    found = Counter()
    for term in set(words(question)):
        having = sum(term in d for d in docs)
        idf = math.log(1 + (len(docs) - having + 0.5) / (having + 0.5))
        for i, d in enumerate(docs):
            if term in d:
                found[i] += idf * d[term] * 2.2 / (d[term] + 1.2 * (0.25 + 0.75 * sum(d.values()) / mean))
    best = sorted(found, key=lambda i: (-found[i], i))[:top_k]
    return [chunks[i] for i in best]
