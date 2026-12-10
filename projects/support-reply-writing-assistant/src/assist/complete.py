"""Autocomplete from a word n-gram model of past replies: small, fast and local."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from assist.corpus import TRAIN

_START = "<s>"


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.?!])\s+", text) if s]


class PhraseModel:
    def __init__(self, replies: list[str] = TRAIN, order: int = 4, max_words: int = 2, min_share: float = 0.6):
        self.order, self.max_words, self.min_share = order, max_words, min_share
        self.next: dict[tuple, Counter] = defaultdict(Counter)
        for reply in replies:
            for sentence in _sentences(reply):
                words = [_START, *sentence.split()]
                for i in range(1, len(words)):
                    for n in range(1, order + 1):
                        if i - n >= 0:
                            self.next[tuple(w.lower() for w in words[i - n : i])][words[i]] += 1

    def _predict(self, context: list[str], partial: str = "") -> str:
        for n in range(min(self.order, len(context)), 0, -1):
            options = self.next.get(tuple(w.lower() for w in context[-n:]))
            if not options:
                continue
            matching = {w: c for w, c in options.items() if w.lower().startswith(partial.lower()) and len(w) > len(partial)}
            if not matching:
                continue
            word, count = max(matching.items(), key=lambda kv: (kv[1], kv[0]))
            # a single common word of context is too weak to guess from, unless the user already typed part of it
            if count / sum(matching.values()) >= self.min_share and (n > 1 or partial or context[-1] == _START):
                return word
            return ""
        return ""

    def _seen(self, context: list[str], word: str) -> bool:
        key = (context[-1].lower(),)
        return word.lower() in (w.lower() for w in self.next.get(key, ()))

    def complete(self, text: str) -> str:
        """The text to append at the cursor, or an empty string when unsure."""
        if not text.strip():
            return ""
        tail = _sentences(text)[-1] if not re.search(r"[.?!]\s*$", text) else ""
        words = tail.split()
        partial = words.pop() if words and not text[-1].isspace() else ""
        context = [_START, *words]
        # right after an accepted suggestion the cursor sits on a finished word, so predict the one after it
        if partial and not self._predict(context, partial) and self._seen(context, partial):
            context.append(partial)
            partial = ""
        out = ""
        for i in range(self.max_words):
            word = self._predict(context, partial if i == 0 else "")
            if not word:
                break
            if i == 0 and partial:
                out = word[len(partial) :]
            else:
                out += (" " if out or not text[-1].isspace() else "") + word
            context.append(word)
            if word[-1] in ".?!":
                break
        return out
