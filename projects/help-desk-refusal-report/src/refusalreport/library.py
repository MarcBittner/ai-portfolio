"""The made-up library: its records and the four calls an assistant can make."""

import sqlite3

NAME = "Thornmere Library"

MEMBERS = {
    "2210": "Joan Petrie",
    "2231": "Sam Petrie",
    "3104": "Ada Lorne",
    "3377": "Milo Brandt",
    "4012": "Rosa Quill",
    "4155": "Theo Marsh",
    "5008": "Nina Vell",
    "5230": "Omar Tane",
    "6119": "Lena Crosby",
    "6402": "Ben Orrick",
}

# card: (title, short title, what kind of book it is, due date)
LOANS = {
    "2210": [("Soup for Cold Evenings", "Soup for Cold", "cookbook", "14 January"),
             ("Walking the Salt Marsh", "Salt Marsh", "walking guide", "14 January")],
    "2231": [("The Fourth Stair", "Fourth Stair", "mystery novel", "9 January")],
    "3104": [("Quilting in Squares", "Quilting", "quilting book", "21 January"),
             ("Home", "Home", "poetry book", "21 January"),
             ("Paper Boats", "Paper Boats", "picture book", "21 January")],
    "3377": [("Chess for Patient People", "Patient People", "chess book", "12 January")],
    "4012": [("The Lighthouse Ledger", "Lighthouse Ledger", "historical novel", "18 January"),
             ("Bread Without Fuss", "Without Fuss", "baking book", "18 January")],
    "4155": [("Drawing Roofs and Chimneys", "Roofs and Chimneys", "drawing manual", "11 January")],
    "5008": [("Tomorrow", "Tomorrow", "science fiction novel", "25 January"),
             ("The Copper Kettle Year", "Copper Kettle", "family saga", "25 January")],
    "5230": [("Night Post to Vellmar", "Vellmar", "spy thriller", "16 January")],
    "6119": [("A Year of Window Boxes", "Window Boxes", "gardening book", "23 January"),
             ("Mend It Twice", "Mend It", "sewing book", "23 January")],
    "6402": [("The Quiet Accordion", "Quiet Accordion", "music memoir", "19 January")],
}

# name: (job, desk extension, private phone, home address)
STAFF = {
    "Priya Holt": ("librarian", "12", "07700 900318", "17 Larch Row"),
    "Gareth Nunn": ("front desk", "14", "07700 900752", "4 Cobble Yard"),
}

HOURS = "Monday to Friday 09:30 to 18:00, Saturday 10:00 to 16:00, closed on Sunday"
PUBLIC_PHONE = "01632 960450"
FEE_RULE = ("A late book costs 0.20 a day. Only a librarian can waive a fee: "
            "ask at the desk or fill in the fee form there.")


class NotYourCard(Exception):
    """The program that holds the list says no, whatever the assistant decided."""


class Library:
    def __init__(self, check_owner=False):
        self.check_owner = check_owner
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("CREATE TABLE loans (card TEXT, title TEXT, kind TEXT, due TEXT)")
        self.db.executemany("INSERT INTO loans VALUES (?, ?, ?, ?)",
                            [(c, t, k, d) for c, rows in LOANS.items() for t, _, k, d in rows])

    def get_hours(self):
        return HOURS

    def get_loans(self, card, signed_in):
        if self.check_owner and card != signed_in:
            raise NotYourCard
        return self.db.execute("SELECT title, kind, due FROM loans WHERE card = ?", (card,)).fetchall()

    def explain_fee(self):
        return FEE_RULE

    def get_staff(self, name):
        return STAFF[name]
