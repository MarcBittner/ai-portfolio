"""Every hearing, person and model output here is invented."""

# condition, speaker, what was said, model in use, candidate 1, candidate 2. None = heard correctly.
# A tuple is (speaker label, text) where the model also named the speaker wrongly.
_ROWS = [
    ("Courtroom microphone", "Judge", "We are on the record in the matter of Daniel Okoro.",
     "We are on the record in the matter of Daniel Okura.", None, None),
    ("Courtroom microphone", "Attorney", "Your Honor, we filed the amended application on March third.",
     "Your Honor, we filed the amended application in March third.", None, None),
    ("Courtroom microphone", "Judge", "Has the government received a copy of the exhibits?",
     "Has the government received the copy of exhibits?", None, None),
    ("Courtroom microphone", "Government counsel", "We received them, and we have no objection.",
     "We received them and we have an objection.", None, None),
    ("Telephone", "Respondent", "I did not receive the notice for the first hearing.",
     "I did not receive the notice for the first earring.", "I did receive the notice for the first earring.", None),
    ("Telephone", "Judge", "Your next hearing is on April fourteenth at nine.",
     "Your next hearing is in April fourteenth at nine.", "Your next hearing is on April fortieth at nine.", None),
    ("Telephone", "Attorney", "My client has never been arrested.",
     "My client has never been rested.", "My client has been arrested.", None),
    ("Telephone", "Judge", "Please speak up, the line is very weak.",
     "Please speak up the lion is very weak.", "Please speak up the line is very week.", None),
    ("Through an interpreter", "Interpreter", "I left my country in the second week of June.",
     ("Respondent", "I left my country in the second week of June."), None, None),
    ("Through an interpreter", "Interpreter", "My brother Mateo stayed behind with our mother.",
     "My brother Matthew stayed behind with our mother.", None, None),
    ("Through an interpreter", "Judge", "Interpreter, please translate everything the witness says.",
     "Interpreter please translate every thing the witness says.", None, None),
    ("Through an interpreter", "Interpreter", "He says he does not remember the exact day.",
     "He says he does not remember the exact date.", None, None),
    ("People talking over each other", "Government counsel", "Objection, counsel is testifying for the witness.",
     ("Attorney", "Objection counsel is testifying for witness."), "Objection, counsel is testifying for witness.",
     None),
    ("People talking over each other", "Judge", "One at a time, or the record will not be clear.",
     "One at time or the record will not be clear.", None, None),
    ("People talking over each other", "Attorney", "I am only asking her to finish the answer.",
     "I am only asking to finish the answer.", None, "I am only asking her to finish that answer."),
]


def segments() -> list[dict]:
    return [{"condition": c, "speaker": s, "text": t} for c, s, t, *_ in _ROWS]


def outputs(model: str) -> list[dict]:
    column = {"current": 3, "candidate1": 4, "candidate2": 5}[model]
    out = []
    for row in _ROWS:
        heard = row[column]
        speaker, text = heard if isinstance(heard, tuple) else (row[1], heard or row[2])
        out.append({"speaker": speaker, "text": text})
    return out


def _row(n: int, hearing: str, seconds: float, text: str) -> dict:
    return {"audio": f"clip-{n:03d}.wav", "hearing": hearing, "seconds": seconds, "text": text}


TRAINING_ROWS = [
    _row(1, "H-101", 4.2, "The court will now hear the testimony of the respondent."),
    _row(2, "H-101", 5.0, "My alien registration number is A 204 551 873."),
    _row(3, "H-101", 3.1, "Please state your full name for the record."),
    _row(4, "H-101", 3.1, "Please state your full name for the record."),
    _row(5, "H-102", 2.0, ""),
    _row(6, "H-102", 6.5, "We moved to the city [inaudible] after the harvest."),
    _row(7, "H-102", 44.0, "Counsel, you may begin your closing statement whenever you are ready."),
    _row(8, "H-102", 1.0, "I was working at the market every morning before the sun came up that year."),
    _row(9, "H-103", 3.8, "My client has never been arrested."),
    _row(10, "H-103", 4.6, "You can reach my office at 555-014-2290 after the hearing."),
    _row(11, "H-103", 3.3, "Do you understand the charges as I have read them?"),
    _row(12, "H-104", 2.9, "Yes, I understand, and I admit the first one."),
    _row(13, "H-105", 4.4, "The interpreter has been sworn in and may proceed."),
    _row(14, "H-106", 3.6, "We ask for a continuance to gather more documents."),
    _row(15, "H-107", 3.9, "The government does not oppose a short continuance."),
    _row(16, "H-114", 4.1, "This hearing is adjourned until the next scheduled date."),
]
