"""Covers names, birth dates and member numbers before a file leaves the server.

The one who plans the week does not need them. What the checks look at is kept: lengths,
an insurer's letter prefix, and whether a date exists.
"""

import datetime
import re


def _date_exists(text):
    if not re.fullmatch(r"\d{8}", text):
        return False
    try:
        datetime.date(int(text[:4]), int(text[4:6]), int(text[6:]))
    except ValueError:
        return False
    return True


def _cover_segment(parts):
    tag = parts[0].lstrip("\r\n")
    if tag == "NM1" and len(parts) > 1 and parts[1] in ("IL", "QC"):
        for index in (3, 4, 5):
            if len(parts) > index:
                parts[index] = "X" * len(parts[index])
        if len(parts) > 9:
            prefix = re.match(r"[A-Za-z]{0,2}", parts[9]).group()
            parts[9] = prefix + "0" * (len(parts[9]) - len(prefix))
    elif tag == "DMG" and len(parts) > 2 and parts[2]:
        parts[2] = "19000101" if _date_exists(parts[2]) else "19000230"
    return parts


def cover(text):
    """The same file with the personal values replaced. A file without a readable first segment gives nothing."""
    if len(text) < 106 or not text.startswith("ISA"):
        return ""
    element, terminator = text[3], text[105]
    return terminator.join(element.join(_cover_segment(piece.split(element))) for piece in text.split(terminator))
