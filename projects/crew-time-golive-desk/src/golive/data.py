"""Invented client, crew, punches, tickets and help articles."""

FIELDS = {
    "employee_id": "Employee ID",
    "name": "Employee name",
    "rate": "Hourly pay rate",
    "job": "Job",
    "cost_code": "Cost code",
    "ignore": "Do not import",
}
REQUIRED = ["employee_id", "name", "rate", "job", "cost_code"]

SHEET_COLUMNS = ["Emp #", "Full Name", "Trade", "Base $", "Site", "Phase"]
SUGGESTED = {"Emp #": "employee_id", "Full Name": "name", "Base $": "rate", "Site": "job"}

ROWS = [
    ["101", "Ana Reyes", "Electrician", "38.00", "Harbor Clinic", "ELEC-ROUGH"],
    ["102", "Ben Ochoa", "Electrician", "36.50", "Harbor Clinic", "ELEC-ROUGH "],
    ["103", "Cal Novak", "Apprentice", "$22", "Harbor Clinic", "ELEC-TRIM"],
    ["104", "Dee Park", "Foreman", "46.00", "Mill St Lofts", "SUPERV"],
    ["104", "Eli Grant", "Electrician", "35.00", "Mill St Lofts", "ELEC-ROUGH"],
    ["106", "Fay Iqbal", "Apprentice", "", "Mill St Lofts", "ELEC-FIN"],
]

JOBS = ["Harbor Clinic", "Mill St Lofts"]
COST_CODES = ["ELEC-ROUGH", "ELEC-TRIM", "SUPERV"]

# Mon-Fri hours per worker, from clock events.
PUNCHES = {
    "Ana Reyes": [10.0, 10.0, 9.5, 8.0, 6.0],
    "Ben Ochoa": [8.0, 8.0, 8.0, 8.0, 8.0],
    "Cal Novak": [9.0, 0.0, 8.0, 8.0, 8.0],
}

OFFLINE_PUNCH = {"worker": "Cal Novak", "day": 1, "hours": 8.5}

ARTICLES = [
    {
        "title": "Clock in when the job site has no signal",
        "keywords": ["offline", "signal", "reception", "clock", "gps"],
        "body": "The app saves the punch on the phone and sends it when signal returns. Open the app once back in range.",
    },
    {
        "title": "Add a new cost code",
        "keywords": ["add", "new", "cost", "code", "phase"],
        "body": "An admin opens Settings, then Cost codes, then Add code. Crews see it at the next clock in.",
    },
    {
        "title": "Reset a crew member's password",
        "keywords": ["password", "reset", "login", "locked"],
        "body": "Open People, pick the person and press Send sign-in link.",
    },
]
