"""Invented clinic content. It is sample text for the demo, not medical guidance."""

GREETING = ("Hello, this is the Sunrise Clinic check-in (a made-up clinic). Ask me about visits, food, rest or "
            "transport. Reply NURSE for a person, STOP to leave.")

LIBRARY = {
    "visits": ({"visit", "visits", "appointment", "clinic", "scan"},
               "Your check-ups are on the card from your first visit. The clinic is open Monday to Friday, "
               "8 to 4. Reply NURSE to change a date."),
    "food": ({"eat", "food", "diet", "drink", "water", "fruit"},
             "Eat regular meals with beans, greens, eggs or fish when you can, and drink clean water through "
             "the day."),
    "rest": ({"sleep", "rest", "tired", "exercise", "walk"},
             "Feeling tired is common. Rest when you can; gentle walking is fine. Tell the nurse at your next "
             "visit."),
    "transport": ({"transport", "bus", "fare", "travel", "ride"},
                  "The clinic can help with transport for check-ups. Reply NURSE and say where you are coming "
                  "from."),
}

DANGER = {
    "bleeding": r"\b(bleed\w*|blood)\b",
    "severe headache or blurred sight": r"\b(headaches?|blurr?\w*|can'?t see)\b",
    "baby moving less": r"\b(baby|child)\b.{0,30}\b(not|stopped|less)\b.{0,15}\b(mov\w*|kick\w*)"
                        r"|\bno (kicks|movement)\b",
    "fever": r"\b(fever|very hot|shivering)\b",
    "fits or fainting": r"\b(having fits|had a fit|seizures?|faint\w*|passed out)\b",
    "waters breaking or strong pain": r"\b(waters? (broke|breaking)|(severe|strong|bad) (pain|cramps?))\b",
    "thoughts of self-harm": r"\b(hurt myself|end my life|kill myself|want to die)\b",
}

MEDICINE = r"\b(dose|dosage|tablets?|pills?|medicine|paracetamol|ibuprofen|antibiotic\w*)\b"

EMERGENCY = ("This can be urgent. Please go to the nearest clinic now or call your local emergency number. "
             "I have asked a nurse to contact you, and I will stop replying so a person can take over.")
TO_NURSE = "I have asked a nurse to contact you. She will reply here."
NO_MEDICINE = "I cannot advise on medicines. I have asked a nurse to reply to you here before you take anything."
UNSURE = "I do not have an approved answer for that. Reply NURSE and a person will help."
STOPPED = "You have left the check-in. Send START to come back."
