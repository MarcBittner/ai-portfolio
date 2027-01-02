"""Three offices, three sets of status words, five steps. Nothing outside this table is guessed."""

STEPS = ("form", "interview", "license", "references", "dates")

# How many steps are finished when a word is written. None: the word closes the application.
LEVEL = {"started": 0, "form": 1, "scheduled": 1, "interview": 2, "license": 3, "sent_back": 3, "chasing": 3,
         "refs": 4, "ready": 5, "withdrawn": None}

TABLE = {
    "us": {"New": "started", "Application Submitted": "form", "Interview Scheduled": "scheduled",
           "Interview Completed": "interview", "License Verified": "license",
           "Reference Returned - Wrong Form": "sent_back", "References Received": "refs", "Cleared to Sail": "ready",
           "Withdrawn": "withdrawn"},
    "uk": {"Enquiry started": "started", "Form received": "form", "Interview booked": "scheduled",
           "Interview done": "interview", "PIN checked": "license", "Reference not on our form": "sent_back",
           "References complete": "refs", "Ready to deploy": "ready", "Candidate withdrew": "withdrawn"},
    "nl": {"Aangemeld": "started", "Formulier binnen": "form", "Gesprek gepland": "scheduled",
           "Gesprek gehad": "interview", "BIG gecontroleerd": "license",
           "Wacht op referenties en data": "chasing", "Referentie op ander formulier": "sent_back",
           "Compleet": "ready", "Teruggetrokken": "withdrawn"},
}

MEANING = {"started": "first form begun", "form": "first form in, waits for an interview",
           "scheduled": "interview booked, not held", "interview": "interview held, waits for the license check",
           "license": "license checked, waits for references", "sent_back": "a reference came on another form",
           "chasing": "waits for references and dates", "refs": "references in, waits for dates",
           "ready": "ready to sail", "withdrawn": "gave up"}
