"""Discrete checks on one reading. They only flag: nothing here changes a model's output."""
import re
import unicodedata

from . import data

CHECKS = {
    "required": "Required field is filled",
    "date": "Date means the same day",
    "number": "Numbers are unchanged",
    "id": "Identifier check digit",
    "place": "Place is in the reference list",
    "glossary": "Glossary term is used",
    "script": "No source script left over",
    "intake": "Name matches the order form",
}
DEFAULT_OFF = ("intake",)

MONTHS_EN = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
MONTHS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
ERAS = {"明治": 1867, "大正": 1911, "昭和": 1925, "平成": 1988, "令和": 2018}
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


def norm(s: str) -> str:
    return unicodedata.normalize("NFKC", s or "").strip()


def source_date(text: str, lang: str) -> tuple | None:
    t = norm(text)
    if m := re.search(r"(明治|大正|昭和|平成|令和)\s*(\d+|元)年\s*(\d+)月\s*(\d+)日", t):
        year = 1 if m[2] == "元" else int(m[2])
        return ERAS[m[1]] + year, int(m[3]), int(m[4])
    if m := re.search(r"(\d{4})\s*[년年]\s*(\d{1,2})\s*[월月]\s*(\d{1,2})\s*[일日]", t):
        return int(m[1]), int(m[2]), int(m[3])
    if m := re.search(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b", t):
        return int(m[3]), int(m[2]), int(m[1])
    if (m := re.search(r"\b(\d{1,2})(?:er)?\s+([a-zéû]+)\s+(\d{4})", t.lower())) and m[2] in MONTHS_FR:
        return int(m[3]), MONTHS_FR.index(m[2]) + 1, int(m[1])
    return None


def english_date(text: str) -> tuple | None:
    t = norm(text).lower()
    if (m := re.search(r"\b([a-z]+)\s+(\d{1,2}),?\s+(\d{4})", t)) and m[1] in MONTHS_EN:
        return int(m[3]), MONTHS_EN.index(m[1]) + 1, int(m[2])
    if (m := re.search(r"\b(\d{1,2})\s+([a-z]+),?\s+(\d{4})", t)) and m[2] in MONTHS_EN:
        return int(m[3]), MONTHS_EN.index(m[2]) + 1, int(m[1])
    return None


def numbers(text: str) -> list:
    return sorted(re.findall(r"\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d)", ".", norm(text))))


def check_digit_ok(value: str) -> bool:
    stem, _, _ = value.rpartition("-")
    return bool(stem) and data.with_check_digit(stem) == value


def run(kind: str, lang: str, read: str, out: str, intake_name: str = "", off: tuple = DEFAULT_OFF) -> list:
    flags = []

    def flag(check: str, why: str):
        if check not in off:
            flags.append({"check": check, "label": CHECKS[check], "why": why})

    if not norm(read) or not norm(out):
        flag("required", "Nothing was read or nothing was translated.")
        return flags
    if kind == "date":
        a, b = source_date(read, lang), english_date(out)
        if a is None or b is None:
            flag("date", "The date could not be read on both sides.")
        elif a != b:
            flag("date", f"The source says {a[0]}-{a[1]:02}-{a[2]:02}, the translation says {b[0]}-{b[1]:02}-{b[2]:02}.")
    elif numbers(read) != numbers(out):
        flag("number", f"Source numbers {', '.join(numbers(read)) or 'none'}; translation numbers {', '.join(numbers(out)) or 'none'}.")
    if kind == "id" and not check_digit_ok(norm(read)):
        flag("id", "The last digit does not fit the rest, so a digit was likely misread.")
    if kind == "place":
        want = data.PLACES.get(norm(read))
        if want is None:
            flag("place", f"“{read}” is not a known place.")
        elif want != norm(out):
            flag("place", f"The reference list writes this place as “{want}”.")
    for g_lang, term, english in data.GLOSSARY:
        if g_lang == lang and term in read and english.lower() not in out.lower():
            flag("glossary", f"“{term}” must be translated with “{english}”.")
    if CJK.search(out):
        flag("script", "The translation still holds source characters.")
    if kind == "name" and intake_name and norm(out).lower() != norm(intake_name).lower():
        flag("intake", f"The order form spells the name “{intake_name}”.")
    return flags
