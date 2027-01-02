"""Finds the claims in a sentence. What it cannot read is left over, and the caller hands that to a person."""

import re

FIBER = r"(cotton|polyester|spandex|nylon|other fiber)"
PCT = r"(\d{1,3})\s?(?:%|percent)\s+(?:combed |ring-spun |ringspun )?" + FIBER
COMPOSITION = re.compile(rf"{PCT}(?:(?:\s*,\s*and\s+|\s*,\s*|\s+and\s+|\s+with\s+|\s*/\s*|\s+){PCT})*(?:\s+(?:blend|mix))?", re.IGNORECASE)
PAIR = re.compile(rf"\b(\d{{1,2}})/(\d{{1,2}})\s+(?:(?:mix|blend) of\s+)?{FIBER}(?:\s+and\s+|[\s/-]+){FIBER}"
                  r"(?:\s+(?:blend|mix))?", re.IGNORECASE)
MINIMUM = re.compile(rf"\bat least (\d{{1,3}}\s?%|half)\s+{FIBER}", re.IGNORECASE)
ALL = re.compile(rf"\b(?:all[- ]|pure |nothing but |entirely |fully |only ){FIBER}", re.IGNORECASE)
MAIN = re.compile(rf"\b(?:mostly {FIBER}|{FIBER}[- ]rich)", re.IGNORECASE)
BLEND = re.compile(rf"\b(?:(?:a )?(?:blend|mix) of {FIBER} and {FIBER}|{FIBER}(?:\s+and\s+|-|\s+){FIBER}"
                   r"(?:\s+(?:blend|mix))?)", re.IGNORECASE)
NAME = re.compile(rf"\b{FIBER}\b", re.IGNORECASE)

SHRINK_NEVER = re.compile(r"\b(?:(?:it )?(?:will|does) (?:not|never) shrink|won'?t shrink|never shrinks?|"
                          r"shrink[- ]?(?:proof|free)|(?:zero|no) shrink(?:age|ing)?|keeps? its exact size)\b", re.IGNORECASE)
SHRINK_UP_TO = re.compile(
    r"\b(?:(?:(?:it )?(?:may|can|might|could) )?(?:still )?shrinks?(?:age)?(?: by)?(?: up to| about| around)? "
    r"(\d+)\s?% in length(?: and (?:up to )?(\d+)\s?% in width)?|"
    r"(?:up to |about )?(\d+)\s?% (?:shrink(?:age)?) in length(?: and (\d+)\s?% in width)?(?: still possible)?)", re.IGNORECASE)
PRESHRUNK = re.compile(r"\bpre[- ]?shrunk\b", re.IGNORECASE)
WEIGHT = re.compile(r"\b(\d+(?:\.\d+)?)[- ]?(oz|ounces?|gsm|g/m2)\b(?:\)| per square yard)?", re.IGNORECASE)
USA = re.compile(r"\b(?:made|sewn|knit) in (?:the )?(?:usa|u\.s\.a\.|united states|america)(?!\w)", re.IGNORECASE)
IMPORTED = re.compile(r"\bimported\b", re.IGNORECASE)
PRINTED = re.compile(r"\b(?:(?:the )?(?:neck )?label is printed|printed (?:neck )?label|heat[- ]transfer label|"
                     r"tagless|tag[- ]free|no (?:scratchy )?(?:sewn[- ]in )?tags?(?: to scratch| can scratch your neck|"
                     r" at your neck)?)\b", re.IGNORECASE)
WOVEN = re.compile(r"\bsewn[- ]in woven (?:neck )?label\b", re.IGNORECASE)
TEARAWAY = re.compile(r"\btear[- ]away (?:neck )?label\b", re.IGNORECASE)
OPAQUE = re.compile(r"\b(?:not see[- ]through|not sheer|opaque)\b", re.IGNORECASE)
SIZE = r"(?:XXS|XS|S|M|L|XL|[2-5]XL)"
SIZES = re.compile(rf"\b(?:[Ss]izes?(?: run)?(?: from)? )?\b({SIZE})\s?(?:to|through|-)\s?({SIZE})\b")
NO_FACT = re.compile(
    r"\b(?:(?:moisture|sweat)[- ]wicking|wick(?:s|ing)? (?:away )?(?:sweat|moisture)|wicking|"
    r"keeps? you (?:dry|warm|cool)|quick[- ]dry(?:ing)?|(?:wrinkle|odou?r|stain|water)[- ](?:free|resistant|proof)|"
    r"anti[- ]?(?:microbial|bacterial)|stops? smells|UPF ?\d*|sun protection|no pilling|(?:won'?t|never) (?:pill|fade)|"
    r"squat[- ]proof|prevents? blisters|(?:lab|wash)[- ]tested|breathable|organic|recycled|"
    r"holds? in (?:body )?heat)\b", re.IGNORECASE)
SPORT = re.compile(r"wick|sweat|dry", re.IGNORECASE)
COMPARISON = re.compile(
    r"\b(?:softest|warmest|thickest|heaviest|lightest|coziest|cosiest|finest|best|most \w+ (?:you|ever|around)|"
    r"than (?:any|every|all)\b|(?:any|every) (?:body|foot)|one size fits|nothing beats|no other|number one|unbeatable|"
    r"unmatched)|#1", re.IGNORECASE)
NEGATION = re.compile(r"\b(?:not|no|never|without|n't)\b[^,.;]{0,25}$|n't\b[^,.;]{0,25}$", re.IGNORECASE)
LEFT_OVER = re.compile(
    r"\d|%|\b(?:percent|cotton|polyester|poly|spandex|nylon|elastane|fib(?:er|re)s?|blends?|shrink\w*|wick\w*|sweat|"
    r"dry\w*|test\w*|lab|certif\w*|guarantee\w*|\w*proof|\w*resist\w*|see[- ]through|sheer|opaque|odou?r\w*|smells?|"
    r"wrinkl\w*|pill(?:s|ing)?|fades?|blisters?|made in|import\w*|origin|america\w*|stateside|overseas|usa|mill|"
    r"weigh\w*|gsm|ounces?|half|parts? in|hundred|organic|recycled|handmade|zero)\b", re.IGNORECASE)


def color_scope(garment: dict):
    names = sorted(garment["colors"], key=len, reverse=True)
    word = "|".join(re.escape(n) for n in names)
    return re.compile(rf"\b(?:(?P<color>{word})|(?P<solid>solid (?:colou?rs|shades)|solids)|"
                      r"(?P<heather>heathers?(?: (?:colou?rs|shades))?|heathered shades)|"
                      r"(?P<every>(?:every|all) (?:colou?rs?|shades?)(?: we offer)?|whichever colou?r you pick))\b", re.IGNORECASE)


def scopes(garment: dict, text: str) -> list[tuple[int, int, list[str]]]:
    found = []
    for m in color_scope(garment).finditer(text):
        heathers = garment.get("heathers", [])
        if m["color"]:
            names = [c for c in garment["colors"] if c.lower() == m["color"].lower()]
        elif m["solid"]:
            names = [c for c in garment["colors"] if c not in heathers]
        elif m["heather"]:
            names = list(heathers)
        else:
            names = list(garment["colors"])
        found.append((m.start(), m.end(), names))
    return found


LIST_GAP = re.compile(r"^\s*(?:,|and|or|, and|, or|&)?\s*(?:the |in )?$", re.IGNORECASE)


def named_colors(text: str, found: list, start: int, end: int, after: int) -> list[str] | None:
    """Colors bound to the claim at text[start:end]: "Heathers are X", "X in Black and Navy"."""
    chain = [s for s in found if s[0] >= end]
    if chain and re.match(r"^\s*(?:in|for|on)\s+(?:the |our )?$", text[end:chain[0][0]], re.IGNORECASE):
        names, last = list(chain[0][2]), chain[0][1]
        for s in chain[1:]:
            if not LIST_GAP.match(text[last:s[0]]):
                break
            names, last = names + s[2], s[1]
        return names
    before = [s for s in found if after <= s[0] and s[1] <= start]
    if before and re.match(r"^\s*(?:shirts? |ones? )?(?:are|is|:|come in|get|in)\s*(?:a |an )?$",
                           text[before[-1][1]:start], re.IGNORECASE):
        names, first = list(before[-1][2]), before[-1][0]
        for s in reversed(before[:-1]):
            if not LIST_GAP.match(text[s[1]:first]):
                break
            names, first = s[2] + names, s[0]
        return names
    return None


def fibers(text: str) -> list[tuple[int, int, dict]]:
    """Fabric claims, most exact pattern first; a later pattern never re-reads the same words."""
    found: list[tuple[int, int, dict]] = []

    def add(m, mode, parts):
        if not any(m.start() < e and s < m.end() for s, e, _ in found):
            found.append((m.start(), m.end(), {"mode": mode, "parts": parts}))

    for m in MINIMUM.finditer(text):
        add(m, "min", {m[2].lower(): 50 if m[1].lower() == "half" else int(m[1].rstrip(" %"))})
    for m in PAIR.finditer(text):
        add(m, "exact", {m[3].lower(): int(m[1]), m[4].lower(): int(m[2])})
    for m in COMPOSITION.finditer(text):
        add(m, "exact", {f.lower(): int(p) for p, f in re.findall(PCT, m[0], re.IGNORECASE)})
    for m in ALL.finditer(text):
        add(m, "exact", {m[1].lower(): 100})
    for m in MAIN.finditer(text):
        add(m, "main", {(m[1] or m[2]).lower(): 1})
    for m in BLEND.finditer(text):
        add(m, "name", {g.lower(): 1 for g in m.groups() if g})
    for m in NAME.finditer(text):
        add(m, "name", {m[1].lower(): 1})
    return sorted(found, key=lambda x: x[0])
