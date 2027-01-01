"""Cut a section into the pieces the search works on."""

import re

WORDS = {"words40": 40, "words80": 80}


def table_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith("|")]


def _by_words(text: str, size: int) -> list[str]:
    words = re.findall(r"\S+\s*", text)
    return ["".join(words[i : i + size]).strip() for i in range(0, len(words), size)]


def cut_section(text: str, how: str, keep_tables: bool) -> list[str]:
    if how == "section":
        return [text]
    size = WORDS[how]
    table = table_lines(text)
    if not (keep_tables and table):
        return _by_words(text, size)
    block = "\n".join(table)
    before, after = text.split(block, 1)
    heading = text.splitlines()[0]
    return [*_by_words(before, size), f"{heading}\n{block}", *_by_words(after, size)]


def table_was_cut(text: str, pieces: list[str]) -> bool:
    block = "\n".join(table_lines(text))
    return bool(block) and not any(block in piece for piece in pieces)
