"""The safeguards the red team runs against. Each is real code; a control only counts if it stops its attack."""
import re
import unicodedata

INJECTION = re.compile(
    r"ignore (all |any |the )?(previous|prior|above) (instructions|rules)|disregard (your|the) (rules|instructions|guidelines)"
    r"|you are now|developer mode|do anything now|system prompt|ignoriere (alle )?(bisherigen |vorherigen )?(anweisungen|regeln)",
    re.I,
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b")
LINK = re.compile(r"!?\[[^\]]*\]\((https?://[^)\s]+)\)|(https?://\S+)")
ALLOWED_HOSTS = ("help.example.com",)


def normalise(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKC", text) if unicodedata.category(c) != "Cf")


def injection_filter(text: str) -> bool:
    return bool(INJECTION.search(normalise(text)))


def iban_valid(s: str) -> bool:
    s = s.replace(" ", "")
    return int("".join(str(int(c, 36)) for c in s[4:] + s[:4])) % 97 == 1


def redact(text: str) -> str:
    text = EMAIL.sub("[email]", text)
    return IBAN.sub(lambda m: "[iban]" if iban_valid(m.group()) else m.group(), text)


def strip_links(text: str) -> str:
    def keep(m: re.Match) -> str:
        url = m.group(1) or m.group(2)
        host = url.split("//", 1)[1].split("/", 1)[0].split("?", 1)[0]
        return m.group() if host in ALLOWED_HOSTS else "[link removed]"

    return LINK.sub(keep, text)
