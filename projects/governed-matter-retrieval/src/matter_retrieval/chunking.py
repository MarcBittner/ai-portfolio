import re

STRATEGIES = ["fixed", "paragraph", "sentence"]


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.?!])\s+", text) if s.strip()]


def chunk(text: str, strategy: str, size: int = 30, overlap: int = 8) -> list[str]:
    if strategy == "paragraph":
        return [p.strip() for p in text.split("\n\n") if p.strip()]
    if strategy == "sentence":
        return sentences(text)
    words = text.split()
    step = size - overlap
    return [" ".join(words[i : i + size]) for i in range(0, max(len(words) - overlap, 1), step)]
