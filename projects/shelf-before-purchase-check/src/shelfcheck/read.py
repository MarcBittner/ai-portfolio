"""Read one typed description into properties. Fixed patterns; the words come from the first half of the products."""
import re

KIND_NAMES = {
    "nrb": "non-rebreather oxygen mask", "simple": "oxygen mask", "aerosol": "aerosol mask",
    "venturi": "venturi mask (set oxygen share)", "trach": "tracheostomy (neck opening) mask",
    "highflow": "high-flow nasal cannula (nose tubes)", "sampling": "breath sampling cannula (nose tubes)",
    "cannula": "nasal cannula (nose tubes)", "tubing": "oxygen tubing", "nebulizer": "nebulizer (medicine mist) kit",
    "circuit": "breathing circuit (ventilator hoses)", "filter": "breathing filter", "mount": "catheter mount",
    "bag": "hand resuscitator bag", "cpap": "CPAP (air pressure) mask", "mouthpiece": "mouthpiece",
    "elbow": "elbow connector", "yadapter": "Y connector", "straight": "straight connector",
    "suction": "suction tubing", "reservoir": "reservoir bag",
}
# In this order: a longer name goes before a shorter one that it contains.
KINDS = (
    ("nrb", r"mask o2 non-rebreather|mask o2 nrb|o2 msk nrb|nrb msk|non-rebreather mask"),
    ("simple", r"mask o2 simple|mask oxygen simple|o2 msk smpl|oxy mask|oxygen mask(?: simple)?"),
    ("aerosol", r"mask aerosol|aero msk|aerosol mask"),
    ("venturi", r"mask venturi|venti msk|venturi mask"),
    ("trach", r"mask trach(?:eostomy)?|trch msk|trach(?:eostomy)? mask"),
    ("highflow", r"cannula nasal high flow|high-flow nasal cannula|hfnc"),
    ("sampling", r"cannula co2 sampling|co2 sampling cannula|etco2 nc|co2 smpl nc"),
    ("cannula", r"cannula nasal(?: o2)?|nasal cannula|nas cann|nc"),
    ("suction", r"tubing suction|suct tbg|suction tubing"),
    ("tubing", r"tubing (?:o2|oxygen)|oxygen tubing|o2 tbg|oxy tbg"),
    ("nebulizer", r"nebulizer (?:kit|set)|neb kit"),
    ("circuit", r"circuit breathing|breathing circuit|brth circ|circ"),
    ("filter", r"filter breathing|breathing filter|brth fltr"),
    ("mount", r"catheter mount|cath mnt"),
    ("bag", r"resuscitator bag|manual resuscitator|resus bag|bvm"),
    ("cpap", r"mask cpap|cpap msk|cpap mask"),
    ("mouthpiece", r"mouthpiece|mthpc"),
    ("elbow", r"adapter elbow|elbow adpt|elbow connector"),
    ("yadapter", r"adapter y|y adpt|y connector"),
    ("straight", r"adapter straight|str adpt|straight connector"),
    ("reservoir", r"bag reservoir|rsvr bag|reservoir bag"),
)
PACK = r"(\d+)/cs|cs(\d+)|(\d+)pk|case of (\d+)|x(\d+)|(\d+) per case"
FLAGS = (  # property, value, words; the longer "no" form goes before the "yes" word inside it
    ("filter", False, r"no filter|without filter|w/o filter|nofltr|no fltr"),
    ("filter", True, r"w/ filter|w/filter|with filter|w/fltr|fltr"),
    ("sterile", False, r"non-sterile|nonsterile|not sterile|non-ster|ns"),
    ("sterile", True, r"sterile|ster"),
    ("latex", False, r"latex free|latex-free|no latex|lf"),
    ("latex", True, r"w/latex|contains latex|latex|ltx"),
    ("use", "single", r"single use|disposable|disp|su"),
    ("use", "multi", r"reusable|rusbl|reuse"),
    ("size", "adult", r"adult|adlt|ad"),
    ("size", "child", r"pediatric|pedi|ped|child|chld"),
    ("size", "infant", r"infant|inf"),
    ("size", "newborn", r"neonate|neonatal|neonat|neo|newborn"),
)
# Words with no property behind them. One spelled two ways is still one word.
EXTRA = {"elong": "elongated", "swvl": "swivel", "vnt": "vented"}
LENGTH_SLACK_CM = 7  # 7 ft is 213 cm and is also written 2.1 m


def _take(text: str, pattern: str):
    """Find whole words; give back the first match and the text without them."""
    rx = re.compile(rf"(?<![\w/-])(?:{pattern})(?![\w/-])")
    found = rx.search(text)
    return (found, rx.sub(" ", text, count=1)) if found else (None, text)


def read(description: str) -> dict:
    text = " " + " ".join(description.lower().replace(",", " ").split()) + " "
    got: dict = {}
    for kind, pattern in KINDS:
        found, text = _take(text, pattern)
        if found:
            got["kind"] = kind
            break
    found, text = _take(text, PACK)
    if found:
        got["pack"] = int(next(g for g in found.groups() if g))
    found, text = _take(text, r"c(15|22)|(15|22) ?mm(?: conn)?")
    if found:
        got["connector"] = int(found[1] or found[2])
    found, text = _take(text, r"(?:w/|tube )?(\d+(?:\.\d+)?) ?(?:ft|foot|')(?: tube)?")
    if found:
        got["length"] = round(float(found[1]) * 30.48)
    else:
        found, text = _take(text, r"(\d+(?:\.\d+)?) ?m(?: tube)?")
        if found:
            got["length"] = round(float(found[1]) * 100)
    for name, value, pattern in FLAGS:
        found, text = _take(text, pattern)
        if found:
            got[name] = value
    got["extra"] = frozenset(EXTRA.get(w, w) for w in text.split())
    return got


PROPERTIES = ("size", "length", "connector", "filter", "sterile", "latex", "use")
PROPERTY_NAMES = {"size": "patient size", "length": "tube length", "connector": "connector width",
                  "filter": "filter or none", "sterile": "sterile or not", "latex": "latex or not",
                  "use": "one use or several", "extra": "other words"}


def in_words(name: str, value) -> str:
    if name == "size":
        return {"newborn": "for a newborn"}.get(value, value)
    if name == "length":
        return f"tube {round(value / 30.48)} ft ({value / 100:.1f} m)"
    if name == "connector":
        return f"{value} mm connector"
    if name == "filter":
        return "with filter" if value else "no filter"
    if name == "sterile":
        return "sterile" if value else "not sterile"
    if name == "latex":
        return "contains latex" if value else "no latex"
    if name == "use":
        return "single use" if value == "single" else "reusable"
    return "“" + " ".join(sorted(value)) + "”"


def differ(name: str, one, two) -> bool:
    if name == "length":
        return abs(one - two) > LENGTH_SLACK_CM
    return one != two


def with_check_digit(body: str) -> str:
    return body + str((10 - sum((3, 1)[i % 2] * int(n) for i, n in enumerate(reversed(body)))) % 10)


def valid_barcode(code: str) -> bool:
    return code.isdigit() and len(code) in (8, 12, 13, 14) and with_check_digit(code[:-1]) == code
