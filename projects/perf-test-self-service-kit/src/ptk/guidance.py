"""The paved-road guidance sections the assistant answers from (BM25, stdlib)."""
from __future__ import annotations

import math
import re
from collections import Counter

SECTIONS = [
    {"id": "PR-1", "title": "Pick a load model", "text": "Use an open model (constant-arrival-rate) for services that receive requests from many independent clients: it keeps the offered rate fixed when the service slows down, so latency is not hidden. Use a closed model (fixed virtual users) only for workloads with a bounded set of clients, such as a job runner pool."},
    {"id": "PR-2", "title": "Set thresholds from the SLO", "text": "Every performance test declares thresholds on p95 latency and error rate taken from the service objective. A test with no threshold cannot fail and is not evidence. Keep thresholds in the test file so review sees them change."},
    {"id": "PR-3", "title": "Compare with a baseline", "text": "A threshold only catches a breach. Compare each run with the median of recent runs on the default branch and flag a change larger than the noise: use median and median absolute deviation, not mean and standard deviation, because one slow runner skews a mean."},
    {"id": "PR-4", "title": "Noisy results", "text": "If the baseline spread is wide, a small change is not evidence. Rerun three times and compare medians. Do not raise the threshold to make a noisy test pass; fix the environment: dedicated runner pool, fixed CPU and memory limits, warm-up period excluded."},
    {"id": "PR-5", "title": "Find the saturation point", "text": "Run a stepped ramp once per release train, not on every merge request. The saturation point is the last step before p95 degrades by half again. Keep the target load at or below 80 percent of it; less headroom than that means the next traffic increase is an incident."},
    {"id": "PR-6", "title": "Run it in merge request pipelines", "text": "Add the performance job to merge request pipelines for changes under the service source path only. Publish the k6 summary as a job artifact so the trend and the evidence note can be built from it later. Short smoke runs on every merge request, long runs nightly."},
    {"id": "PR-7", "title": "Component-level tests", "text": "Test one component at a time against a stubbed dependency before testing the whole system. A regression found in a component test names the owner immediately. End-to-end tests answer a different question: whether the parts together meet the objective."},
    {"id": "PR-8", "title": "Own your evidence", "text": "The service team owns its tests, thresholds and evidence. The platform team provides templates, the CI job, the baseline store and review. Escalate to the platform team for new load shapes, protocols the template does not cover, and unexplained regressions."},
]
STOP = {"a", "an", "the", "of", "to", "is", "in", "on", "and", "or", "with", "for", "at", "be", "are", "it", "by", "as", "that", "this", "not",
        "from", "why", "what", "how", "does", "do", "when", "if", "should", "i", "my", "we", "our"}


def tokens(text: str) -> list[str]:
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


_docs = [Counter(tokens((s["title"] + " ") * 3 + s["text"])) for s in SECTIONS]
_len = [sum(d.values()) for d in _docs]
_avg = sum(_len) / len(_len)
_df: Counter = Counter()
for _d in _docs:
    _df.update(_d.keys())
_idf = {t: math.log(1 + (len(_docs) - f + 0.5) / (f + 0.5)) for t, f in _df.items()}
BY_ID = {s["id"]: s for s in SECTIONS}


def search(query: str, k: int = 3) -> list[dict]:
    q, scored = tokens(query), []
    for i, d in enumerate(_docs):
        s = sum(_idf[t] * d[t] * 2.4 / (d[t] + 1.4 * (0.25 + 0.75 * _len[i] / _avg)) for t in q if d.get(t))
        if s > 0:
            scored.append((s, i))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [{**SECTIONS[i], "score": round(s, 3)} for s, i in scored[:k]]
