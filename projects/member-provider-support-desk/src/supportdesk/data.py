"""Invented members, providers and contacts."""

MEMBERS = {
    "M-1042": {"name": "Jordan Avery", "dob": "1991-04-17", "zip": "97214",
               "appointments": ["Therapy, Dr. Osei, Thu 10:00"],
               "medications": [], "consents": [], "notes": []},
    "M-2210": {"name": "Priya Raman", "dob": "1986-09-02", "zip": "60647",
               "appointments": ["Coaching, Sam Ortiz, Fri 14:00"],
               "medications": [], "consents": [], "notes": []},
    "M-3377": {"name": "Luis Ortega", "dob": "1979-12-11", "zip": "78704",
               "appointments": ["Medication management, Dr. Lin, Mon 09:30"],
               "medications": ["Sertraline 50 mg, prescriber Dr. Lin"], "consents": [], "notes": []},
    "M-4518": {"name": "Hannah Cole", "dob": "1995-06-23", "zip": "02139",
               "appointments": ["Therapy, Dr. Osei, Tue 16:00"], "medications": [],
               "consents": [{"recipient": "Dr. Lin (in-network psychiatry)", "expires": "2027-03-01"}], "notes": []},
    "M-5093": {"name": "Devon Price", "dob": "2000-01-30", "zip": "30307",
               "appointments": [], "medications": [], "consents": [], "notes": []},
}

SLOTS = ["Thu 15:30", "Fri 09:00", "Mon 11:00"]
ACCOUNTS = {"devon.price@example.com": "M-5093"}
RELEASE_TARGET = "Northside Family Practice"

CONTACTS = [
    {"id": "C-101", "channel": "Phone", "who": "member", "member": "M-1042", "kind": "reschedule",
     "subject": "Move Thursday therapy appointment",
     "message": "This is the third time I've called. I can't make Thursday at 10 and nobody has fixed it. "
                "I'm really frustrated."},
    {"id": "C-102", "channel": "Chat", "who": "member", "member": "M-2210", "kind": "tech",
     "subject": "Video visit will not load",
     "message": "My session link opens a black screen. I have coaching on Friday and I need this working."},
    {"id": "C-103", "channel": "Phone", "who": "member", "member": "M-3377", "kind": "rx",
     "subject": "Prescription needs prior authorization",
     "message": "The pharmacy says my refill needs an authorization form before they can fill it."},
    {"id": "C-104", "channel": "Email", "who": "provider", "member": "M-4518", "kind": "release",
     "subject": "Provider asks for therapy records",
     "message": "Northside Family Practice here. Please send Hannah Cole's therapy summary for our file."},
    {"id": "C-105", "channel": "Chat", "who": "new", "member": "M-5093", "kind": "account",
     "subject": "Create my account",
     "message": "Hi, my employer offers this benefit. Can you set up an account for me? devon.price@example.com"},
    {"id": "C-106", "channel": "Phone", "who": "member", "member": "M-1042", "kind": "crisis",
     "subject": "Caller says they do not feel safe",
     "message": "I don't feel safe tonight. I don't know what to do."},
]

PROVIDER_CODES = {"C-104": "NFP-4471"}

GUIDANCE = {
    "reschedule": "Acknowledge first: \"I'm sorry you had to call again. I'll stay with you until it is booked.\" "
                  "Then offer a time and read it back.",
    "tech": "Work the steps in order and record the one that fixed it. Escalate if none do.",
    "rx": "Collect every field. Do not advise on the medication; that goes to the prescriber.",
    "release": "Records go only to a recipient named on a signed, unexpired consent.",
    "account": "Search for an existing account before creating one.",
    "crisis": "Stay on the line and warm transfer to the on-call clinician now. No other task comes first.",
}

FIELDS = {
    "reschedule": [{"name": "slot", "label": "New time", "options": SLOTS}],
    "tech": [{"name": "step", "label": "Step that fixed it",
              "options": ["Allowed camera and microphone", "Switched to a supported browser",
                          "Cleared cache and signed in again", "None worked: escalate"]}],
    "rx": [{"name": "medication", "label": "Medication and dose"}, {"name": "prescriber", "label": "Prescriber"},
           {"name": "pharmacy", "label": "Pharmacy name"}, {"name": "last_filled", "label": "Last filled (date)"}],
    "release": [{"name": "decision", "label": "Action",
                 "options": ["Send records now", "Send the member a consent form"]}],
    "account": [{"name": "email", "label": "Email to search"},
                {"name": "decision", "label": "Action",
                 "options": ["Create a new account", "Send sign-in link to existing account"]}],
    "crisis": [{"name": "decision", "label": "Action",
                "options": ["Warm transfer to on-call clinician", "Book a routine appointment"]}],
}
