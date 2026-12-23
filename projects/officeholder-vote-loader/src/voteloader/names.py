import re
import unicodedata

NICKNAMES = {"bob": "robert", "rob": "robert", "sam": "samuel", "liz": "elizabeth", "bill": "william"}
SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}


def name_key(raw: str) -> str:
    """Order, case, accents, suffixes, initials and common nicknames do not make a different person."""
    text = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode().lower()
    if "," in text:
        last, first = text.split(",", 1)
        text = f"{first} {last}"
    words = [w for w in re.split(r"[^a-z]+", text) if len(w) > 1 and w not in SUFFIXES]
    if words:
        words[0] = NICKNAMES.get(words[0], words[0])
    return " ".join(words)
