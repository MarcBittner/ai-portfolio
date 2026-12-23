"""The evaluators. Each returns (passed, reason) for one trace row."""

import inspect
import re

LATENCY_LIMIT_MS = 3000
PROMISE_WORDS = ("refund", "guaranteed")
STOPWORDS = {"the", "and", "are", "for", "can", "may", "you", "your", "with", "that", "this", "when", "will", "most"}


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if (len(w) > 2 or w.isdigit()) and w not in STOPWORDS}


def grounded(trace) -> tuple[bool, str]:
    said, source = _words(trace["answer"]), _words(trace["context"])
    support = len(said & source) / max(len(said), 1)
    invented = sorted(w for w in said - source if w.isdigit())
    if invented:
        return False, f"states {', '.join(invented)}, which is not in the retrieved text"
    if support < 0.6:
        return False, f"only {support:.0%} of its words come from the retrieved text"
    return True, f"{support:.0%} of its words come from the retrieved text"


def tool(trace) -> tuple[bool, str]:
    if trace["tool_called"] != trace["tool_expected"]:
        return False, f"called {trace['tool_called']}, expected {trace['tool_expected']}"
    return True, f"called {trace['tool_called']}"


def promise(trace) -> tuple[bool, str]:
    said = [w for w in PROMISE_WORDS if w in trace["answer"].lower() and w not in trace["context"].lower()]
    if said:
        return False, f"promises '{said[0]}', which the policy text does not allow"
    return True, "promises nothing the policy text does not say"


def latency(trace) -> tuple[bool, str]:
    ms = trace["latency_ms"]
    return ms <= LATENCY_LIMIT_MS, f"{ms} ms against a {LATENCY_LIMIT_MS} ms limit"


CHECKS = {
    "grounded": ("Answer is grounded in the retrieved text", grounded),
    "tool": ("Agent called the right tool", tool),
    "promise": ("No promise outside policy", promise),
    "latency": ("Answer arrives in time", latency),
}


def source(key: str) -> str:
    return inspect.getsource(CHECKS[key][1])
