"""Finds patient data in a learner's question, by the kinds listed in 45 CFR 164.514(b)(2).

It is a set of patterns, not a reader: a name with no title or lead-in word gets through.
"""

import re

LABELS = {
    1: "a name",
    2: "a place smaller than a state",
    3: "a date of a person, or an age over 89",
    4: "a telephone number",
    5: "a fax number",
    6: "an email address",
    7: "a social security number",
    8: "a medical record number",
    9: "a health plan beneficiary number",
    10: "an account number",
    11: "a certificate or licence number",
    12: "a vehicle identifier or licence plate",
    13: "a device serial number",
    14: "a web address",
    15: "an IP address",
    16: "a biometric identifier",
    17: "a full face photograph",
    18: "another unique identifying number or code",
}

CAP = r"[A-Z][a-z’'-]+"
MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
# A value that carries at least three digits, such as A-77315 or XQH884213957.
VALUE = r"((?=[A-Za-z-]*\d[A-Za-z-]*\d[A-Za-z-]*\d)[A-Za-z0-9][A-Za-z0-9-]{3,})"
LEAD = r"[\s:#]*(?:is\s+)?"
NUMBER = r"(?:\s+(?:number|no\.?|id))?"

PERSON = re.compile(
    r"\b(patient|man|woman|child|he|she|his|her|born|dob|admitted|discharged|seen|resident|client)\b", re.I
)

PATTERNS = [
    (1, rf"\b(?:Mr|Mrs|Ms|Miss|Mx)\.?\s+({CAP}(?:\s+{CAP})?)"),
    (1, rf"(?i:\bname is|\bnamed)\s+({CAP}(?:\s+{CAP})+)"),
    (1, rf"(?i:\b(?:patient|client|resident))\s+({CAP}\s+{CAP})"),
    (2, rf"\b(\d{{1,5}}\s+(?:{CAP}\s+){{1,3}}(?:Street|St|Avenue|Ave|Road|Rd|Lane|Drive|Court|Boulevard)\b)"),
    (2, r"(?i:\b(?:zip(?: code)?|postcode))[\s:]*(\d{5})\b"),
    (2, rf"(?i:\b(?:village|town|city|county|parish|hamlet) of)\s+({CAP}(?:\s+{CAP})?)"),
    (2, rf"\b({CAP}\s+County)\b"),
    (5, r"(?i:\bfax)[^\d]{0,15}(\(?\d{3}\)?[ .-]?\d{3}[ .-]\d{4})"),
    (4, r"(?<![\w-])(\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4})\b"),
    (6, r"([\w.+-]+@[\w-]+\.[\w.-]+\w)"),
    (7, r"(?<![\w-])(\d{3}[- ]\d{2}[- ]\d{4})(?![\w-])"),
    (8, rf"(?i:\b(?:mrn|medical record{NUMBER}|chart{NUMBER}|record (?:number|no\.?)))(?i:{LEAD}){VALUE}"),
    (9, rf"(?i:\b(?:medicare|medicaid|member|beneficiary|policy|health plan(?: member)?){NUMBER}){LEAD}{VALUE}"),
    (10, rf"(?i:\baccount{NUMBER}){LEAD}{VALUE}"),
    (11, rf"(?i:\b(?:licen[cs]e(?! plate)|certificate){NUMBER}){LEAD}{VALUE}"),
    (12, rf"(?i:\b(?:licen[cs]e plate|plate{NUMBER}|vin)){LEAD}{VALUE}"),
    (13, rf"(?i:\bserial{NUMBER}){LEAD}{VALUE}"),
    (14, r"\b((?:https?://|www\.)[^\s,]+[^\s,.?!])"),
    (15, r"(?<![\w.])((?:\d{1,3}\.){3}\d{1,3})(?![\w.])"),
    (16, r"(?i)\b(fingerprint|voice ?print|retina(?:l)? scan|iris scan|dna (?:sequence|profile))"),
    (17, r"(?i)\b(full[- ]face (?:photo(?:graph)?|picture|image)|(?:photo(?:graph)?|picture) of (?:the|my) patient)"),
    (18, rf"(?i:\b(?:study|subject|research|patient|participant|trial)(?:\s+(?:study|subject))?\s+id){LEAD}{VALUE}"),
]

DATES = [
    r"\b(\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{2}-\d{2})\b",
    rf"\b({MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+\d{{4}})?)\b",
    rf"\b(\d{{1,2}}\s+{MONTH}(?:\s+\d{{4}})?)\b",
]
AGE = r"(?i)\b((\d{2,3})[- ]year[- ]old|(?:aged?)\s+(\d{2,3})|(\d{2,3}) years old)\b"


def find(question):
    found = []
    for kind, pattern in PATTERNS:
        for match in re.finditer(pattern, question):
            found.append({"kind": kind, "text": match.group(1)})
    # A date is patient data only when it belongs to a person; a rule's effective date is not.
    if PERSON.search(question):
        for pattern in DATES:
            found += [{"kind": 3, "text": m.group(1)} for m in re.finditer(pattern, question)]
    for match in re.finditer(AGE, question):
        if int(next(g for g in match.groups()[1:] if g)) > 89:
            found.append({"kind": 3, "text": match.group(1)})
    return [{**f, "label": LABELS[f["kind"]]} for f in sorted(found, key=lambda f: f["kind"])]
