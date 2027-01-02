"""The one table that brings three offices' status words to the five steps.

The number says how many steps are done once a nurse carries the word. A word that is not in the
table is never guessed.
"""

OFFICES = {"US": "United States", "UK": "United Kingdom", "NL": "Netherlands"}

DONE = {
    "US": {"New": 0, "Interview invite sent": 1, "Interview complete": 2, "License verified": 3,
           "References received": 4, "Cleared to serve": 5},
    "UK": {"Application received": 0, "Invited": 1, "Interviewed": 2, "Registration checked": 3,
           "References complete": 4, "Ready to join": 5},
    # "Dossier compleet" is one word for license checked and references in.
    "NL": {"Aangemeld": 0, "Uitgenodigd": 1, "Gesprek gehad": 2, "Dossier compleet": 4, "Klaar voor vertrek": 5},
}
GAVE_UP = {"US": "Withdrawn", "UK": "Withdrawn", "NL": "Teruggetrokken"}
LATER = {"US": "Available later", "UK": "Later dates", "NL": "Later beschikbaar"}


def known(office, word):
    return word == "" or word in DONE[office] or word in (GAVE_UP[office], LATER[office])


def table():
    rows = []
    for office, done in DONE.items():
        for word, n in done.items():
            if n == 0:
                meaning = "application is in"
            elif office == "NL" and n == 4:
                meaning = "license checked and references in"
            else:
                meaning = ["invited to interview", "interview held", "license checked", "references in",
                           "ready to sail (free weeks agreed)"][n - 1]
            rows.append({"office": OFFICES[office], "word": word, "means": meaning})
        rows.append({"office": OFFICES[office], "word": GAVE_UP[office], "means": "gave up"})
        rows.append({"office": OFFICES[office], "word": LATER[office],
                     "means": "free weeks fall after this sailing: waiting"})
    return rows
