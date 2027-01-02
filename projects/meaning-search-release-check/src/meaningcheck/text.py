"""Lower case, split on punctuation, cut plain plurals."""

import re

WORD = re.compile(r"[a-z0-9]+(?:'[a-z0-9]+)*")


def stem(word):
    """The rule of Lucene's EnglishMinimalStemFilter."""
    if len(word) < 3 or word[-1] != "s" or word[-2] in "us":
        return word
    if word[-2] == "e":
        if len(word) > 3 and word[-3] == "i" and word[-4] not in "ae":
            return word[:-3] + "y"
        if word[-3] in "iaoe":
            return word
    return word[:-1]


def words(text, cut_plurals=True, stop=()):
    found = [w for w in WORD.findall(text.lower()) if w not in stop]
    return [stem(w) for w in found] if cut_plurals else found
