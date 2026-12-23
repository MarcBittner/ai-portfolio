"""Regression gate: a pipeline change ships only if it answers the golden set as well as the current one."""
from . import assess, corpus, index
from .pipeline import Worker
from .queue import Queue
from .tracing import Tracer

CANDIDATES = {
    "current": {"label": "Current: OCR on, sentence chunks", "ocr": True, "size": 400, "hard": False},
    "no-ocr": {"label": "Skip OCR to save cost", "ocr": False, "size": 400, "hard": False},
    "tiny-chunks": {"label": "Fixed 80-character chunks", "ocr": True, "size": 80, "hard": True},
}
_cache: dict[str, dict] = {}


def score(name: str) -> dict:
    if name not in _cache:
        c = CANDIDATES[name]
        files = corpus.load()
        files[corpus.BROKEN] = corpus.corrected()
        store, queue = index.Index(), Queue()
        worker = Worker(store, files, Tracer(), ocr=c["ocr"], size=c["size"], hard=c["hard"])
        for f in corpus.FILES:
            queue.send({"file": f})
        queue.drain(worker.handler)
        got = {q["id"]: assess.read(q, store.search(q["ask"], k=4))[0].status for q in assess.QUESTIONS}
        _cache[name] = {"name": name, "label": c["label"],
                        "correct": sum(got[k] == v for k, v in corpus.GOLDEN.items()), "total": len(corpus.GOLDEN),
                        "misses": [{"question": k, "expected": v, "got": got[k]}
                                   for k, v in corpus.GOLDEN.items() if got[k] != v]}
    return _cache[name]


def gate(name: str) -> dict:
    base, cand = score("current"), score(name)
    return {"baseline": base, "candidate": cand, "ship": cand["correct"] >= base["correct"]}
