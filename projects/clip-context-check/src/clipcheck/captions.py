"""Three checks on a recorded caption: its numbers and quotes are in this cut, and it fits."""

import re
import unicodedata

X_LIMIT = 280
SHORT_SECONDS = 180
_UNITS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
          "sixteen seventeen eighteen nineteen")
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety"
UNITS = {word: value for value, word in enumerate(_UNITS.split())}
TENS = {word: value * 10 for value, word in enumerate(_TENS.split(), 2)}
SCALES = {"thousand": 10**3, "k": 10**3, "million": 10**6, "m": 10**6, "billion": 10**9, "bn": 10**9}


def numbers(text: str) -> set:
    tokens = re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?|[a-z]+", text.lower())
    found, i = set(), 0
    while i < len(tokens):
        total, current, used, start = 0, 0, False, i
        while i < len(tokens):
            token = tokens[i]
            if token[0].isdigit() and not used:
                current = float(token.replace(",", ""))
            elif token in UNITS:
                current += UNITS[token]
            elif token in TENS:
                # "twenty twenty one" is a year.
                current = current * 100 + TENS[token] if 0 < current < 100 else current + TENS[token]
            elif token == "hundred":
                current = (current or 1) * 100
            elif token in SCALES and (used or token not in ("k", "m", "bn")):
                total += (current or 1) * SCALES[token]
                current = 0
            elif token == "and" and used and i + 1 < len(tokens) and (tokens[i + 1] in UNITS or tokens[i + 1] in TENS) \
                    and tokens[i - 1] in ("hundred", "thousand"):
                pass
            else:
                break
            used = True
            i += 1
        if used and not (i - start == 1 and tokens[start] == "one"):
            value = total + current
            found.add(int(value) if value == int(value) else value)
        i = max(i, start + 1)
    return found


def _say(value) -> str:
    if value >= 10**6 and value % 10**5 == 0:
        return f"{value / 10**6:g} million"
    return f"{value:,}"


def _words(text: str) -> str:
    return " " + " ".join(re.findall(r"[a-z0-9]+", text.lower().replace("'", "").replace("’", ""))) + " "


def x_length(text: str) -> int:
    """X's weighted count: a link is 23, an emoji 2, most Latin text 1 and other characters 2."""
    text = unicodedata.normalize("NFC", text)
    text, links = re.subn(r"https?://\S+|www\.\S+", "", text)
    emoji = "[\U0001f000-\U0001faff\u2600-\u27bf][\ufe0f\U0001f3fb-\U0001f3ff]*"
    text, faces = re.subn(f"[\U0001f1e6-\U0001f1ff]{{2}}|{emoji}(?:\u200d{emoji})*", "", text)
    light = ((0, 4351), (8192, 8205), (8208, 8223), (8242, 8247))
    weights = sum(1 if any(a <= ord(c) <= b for a, b in light) else 2 for c in text)
    return weights + 23 * links + 2 * faces


def check_caption(platform: str, caption: str, cut_text: str, seconds: float) -> dict:
    problems = [f"The caption says {_say(n)}; this cut does not." for n in sorted(numbers(caption) - numbers(cut_text))]
    for quote in re.findall(r"[\"“]([^\"“”]+)[\"”]", caption):
        if _words(quote) not in _words(cut_text):
            problems.append(f"The quoted words “{quote}” are not in this cut.")
    limit = None
    if platform == "x":
        count = x_length(caption)
        limit = f"{count} of {X_LIMIT} characters, counted as X counts"
        if count > X_LIMIT:
            problems.append(f"Too long for X: {count} of {X_LIMIT} characters.")
    if platform == "youtube":
        limit = f"clip {round(seconds)} of {SHORT_SECONDS} seconds allowed for a Short"
        if seconds > SHORT_SECONDS:
            problems.append(f"The clip is {round(seconds)} seconds; a YouTube Short holds {SHORT_SECONDS}.")
    return {"ok": not problems, "problems": problems, "limit": limit}
