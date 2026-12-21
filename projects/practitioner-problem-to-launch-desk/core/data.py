INTERVIEWS = [
    {"id": "call-1", "who": "Naturopath, solo practice, 60 active clients",
     "notes": "I spend about 5 hours a week chasing lab results. Clients order panels, the PDF lands in my inbox, and I retype the markers into the chart. "
              "No-shows kill me, around 6 a week at 120 dollars each, and my reminder texts are manual. "
              "I reorder supplements for clients by hand from three vendors and forget who is due. "
              "Charting after a visit takes me 20 minutes and I do it at night."},
    {"id": "call-2", "who": "Functional medicine nutritionist, group of 3",
     "notes": "Lab follow-up is the worst part: 4 hours a week finding which clients have new results and writing the same explanation again. "
              "Clients forget protocols, so I send supplement refill reminders myself, about 3 hours a week. "
              "Insurance superbills take me 2 hours every Friday. Our no-show rate is high on Mondays."},
    {"id": "call-3", "who": "Health coach adding a dispensary",
     "notes": "Supplement reorders are a mess, 4 hours a week, clients text me asking what to take next. "
              "Intake forms are long and clients leave them half done, I chase them for 2 hours a week. "
              "I would pay for anything that tells me which lab results are new and what to say about them."},
]

THEMES = {
    "labs": {"name": "Lab results to chart and client explanation", "words": ["lab", "panel", "marker", "result"],
             "build_days": 9, "ai_cost": 0.04, "slice": "Inbound lab PDF to prefilled chart markers and a draft client explanation the practitioner approves",
             "learn": "Share of draft explanations sent with fewer than three edits", "kill": "Fewer than 30 percent of drafts sent after two weeks with 10 practitioners",
             "probe": "Walk me through the last lab result you handled, from the email arriving to the client hearing back. What did you open, in what order?"},
    "noshow": {"name": "No-shows and appointment reminders", "words": ["no-show", "reminder text", "monday", "appointment"],
               "build_days": 4, "ai_cost": 0.0, "slice": "Reminder text sequence with one-tap confirm or reschedule and a no-show list",
               "learn": "No-show rate before and after, per practitioner", "kill": "No-show rate unchanged after 4 weeks",
               "probe": "What happens in the 24 hours before an appointment today, and who decides to message whom?"},
    "refill": {"name": "Supplement reorders and refill reminders", "words": ["supplement", "reorder", "refill", "protocol", "vendor"],
               "build_days": 6, "ai_cost": 0.01, "slice": "Protocol-aware refill due list with a one-click reorder link per vendor",
               "learn": "Refills placed through the list per week", "kill": "Fewer than 5 refills per practitioner per month",
               "probe": "Show me how you decide a client is due for a refill. Where does that date live?"},
    "billing": {"name": "Insurance superbills", "words": ["superbill", "insurance"],
                "build_days": 8, "ai_cost": 0.0, "slice": "Superbill PDF generated from the visit with codes suggested",
                "learn": "Superbills generated without manual edits", "kill": "Fewer than half of superbills sent unedited",
                "probe": "Which clients actually get a superbill and what do they do with it?"},
    "charting": {"name": "After-visit charting", "words": ["chart", "charting", "notes after"],
                 "build_days": 10, "ai_cost": 0.06, "slice": "Visit transcript to SOAP-style note draft",
                 "learn": "Minutes from visit end to signed note", "kill": "Signed-note time not reduced by a third",
                 "probe": "When you chart at night, what do you skip, and what do you wish you had written down?"},
    "intake": {"name": "Intake forms clients leave unfinished", "words": ["intake", "forms"],
               "build_days": 3, "ai_cost": 0.0, "slice": "Save-and-resume intake with a nudge text after 24 hours",
               "learn": "Intake completion rate", "kill": "Completion rate up less than 10 points",
               "probe": "At which question do clients usually stop, and have you asked them why?"},
}

DESIGN_DETAILS = [
    "Empty state says what to do next, in the practitioner's words, not 'No data'",
    "Inline validation on blur with the fix shown beside the field",
    "Optimistic update on send and approve, with undo for 10 seconds",
    "Every AI draft shows its source and who approved it before the client sees it",
    "Keyboard path for the daily loop; no modal for a two-field edit",
]
