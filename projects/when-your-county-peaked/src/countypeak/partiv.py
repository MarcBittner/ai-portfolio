"""Border dates from Part IV of the Census Bureau's book of 1790-1990 county counts, a scan.

Each line gives a county, its first census, the census since which "no significant change" was made
to its borders, and its FIPS code. A program reads the scan's text layer; a few garbled lines were read
by eye from the page image and are listed here with their page.
"""
import difflib
import re

from .rules import RENAMED

READ_BY_EYE = {  # FIPS: (year, page of the PDF)
    "02020": (1960, 201), "06029": (1870, 203), "12021": (1930, 205), "12059": (1920, 205),
    "12089": (1830, 205), "21049": (1860, 212), "22111": (1880, 213), "31081": (1870, 220),
    "41041": (1900, 226), "51167": (1860, 233), "51177": (1990, 233), "51179": (1790, 233),
}
OLD_NAMES = {now: was for was, now in {"Wade Hampton": "02158", "Shannon": "46102", "Dade": "12086"}.items()}

# Letters the scan puts where digits stand.
DIGITS = str.maketrans({**dict.fromkeys("Ili|", "1"), **dict.fromkeys("OoDQ!", "0"), "B": "8", "Z": "2",
                        ")": None, "'": None})


def parse_line(text):
    """(name, year, FIPS or None) from one line of Part IV, or None where the line is not a county's."""
    line = re.sub(r"[·'.\s]+$", "", text).replace("19!)7", "1907")
    if re.search(r"\d{5}\.\d$", line):  # a county that no longer exists
        return None
    fips = None
    code = re.search(r"(?<![\d.])[·.\s]*(\d{2}[\dP!<]{2}\d)$", line)
    if code:
        fips = code.group(1).replace("P", "0")
        line = line[: code.start(1)].rstrip(" .·")
    words = line.split()
    if len(words) < 2:
        return None
    year = words[-1].translate(DIGITS).strip(".·")
    if re.fullmatch(r"[89]\d\d", year):
        year = "1" + year
    if not re.fullmatch(r"\d{4}", year):
        return None
    year = int(year)
    # 1907: the census taken when Oklahoma became a state.
    if not (1790 <= year <= 1990 and (year % 10 == 0 or year == 1907)):
        return None
    name = re.split(r"\s*[.•·]{2,}|\s+\.?\d", " ".join(words[:-1]))[0].strip(" .•·,")
    return (name, year, fips) if name else None


def _plain(name):
    return re.sub(r"(censusarea|borough|city|county|parish|municipality)$", "", re.sub(r"[^a-z]", "", name.lower()))


def _alike(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.6


def match(lines, names):
    """{FIPS: year}. `lines` are the page text in reading order; `names` maps FIPS to (name, is_city)."""
    rows = [(parsed, text) for parsed, text in ((parse_line(t), t) for t in lines) if parsed]
    found, hit = {}, [None] * len(rows)

    def label(code):
        return _plain(OLD_NAMES.get(code, names[code][0]))

    for i, ((name, year, fips), _) in enumerate(rows):
        # The scan sometimes swaps the first two digits of a code (05001 for 50001).
        for code in [fips, fips[1] + fips[0] + fips[2:]] if fips else []:
            code = RENAMED.get(code, code)
            if code in names and code not in found and _alike(_plain(name), label(code)):
                found[code], hit[i] = year, code
                break
    # Lines whose code is unreadable: match by name within the state of the nearest read line.
    for i, ((name, year, _), text) in enumerate(rows):
        near = sorted((abs(j - i), code[:2]) for j, code in enumerate(hit) if code)[:1]
        if hit[i] or not near or not _plain(name):
            continue
        same = [c for c in names if c[:2] == near[0][1] and c not in found and label(c) == _plain(name)]
        if len(same) > 1:
            same = [c for c in same if names[c][1] == ("city" in text.lower())]
        if len(same) == 1:
            found[same[0]], hit[i] = year, same[0]
    for code, (year, _) in READ_BY_EYE.items():
        if code in names:
            found[code] = year
    return found


def read_pdf(path, first=201, last=236):
    """The text lines of Part IV, left column then right on each page."""
    import pdfplumber

    lines = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages[first - 1 : last]:
            words = page.extract_words(x_tolerance=1.5, y_tolerance=2)
            for right in (False, True):
                column = sorted((w for w in words if (w["x0"] >= page.width / 2) == right),
                                key=lambda w: (w["top"], w["x0"]))
                rows = []
                for w in column:
                    if rows and abs(w["top"] - rows[-1][0]) < 4.5:
                        rows[-1][1].append(w)
                    else:
                        rows.append((w["top"], [w]))
                lines += [" ".join(w["text"] for w in sorted(r, key=lambda w: w["x0"])) for _, r in rows]
    return lines
