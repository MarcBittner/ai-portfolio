def _turns(*pairs):
    return [{"who": "Clinician" if who == "C" else "Patient", "text": text} for who, text in pairs]


def _note(*pairs):
    return [{"section": s, "text": t} for s, t in pairs]


VISITS = {
    "pressure": {
        "title": "Blood pressure follow-up",
        "turns": _turns(
            ("C", "Good morning. How has the high blood pressure been since we started lisinopril?"),
            ("P", "Mostly fine. I take ten milligrams once a day."),
            ("C", "Any chest pain or shortness of breath?"),
            ("P", "No."),
            ("C", "Any dizziness?"),
            ("P", "Yes, a little, when I stand up fast."),
            ("C", "Anything else you take?"),
            ("P", "I've been taking ibuprofen most days for my knee."),
            ("C", "Your blood pressure today is 142 over 90."),
            ("P", "That is higher than I hoped."),
            ("C", "Let's keep the dose, cut back the ibuprofen, keep a blood pressure log, and follow up in four weeks."),
        ),
        "note": _note(
            ("S", "Taking lisinopril 20 mg once a day."),
            ("S", "Denies chest pain or shortness of breath."),
            ("S", "Denies dizziness."),
            ("O", "Blood pressure 142/90."),
            ("O", "Lungs clear to auscultation."),
            ("A", "High blood pressure, above goal."),
            ("P", "Keep a blood pressure log and follow up in 4 weeks."),
        ),
    },
    "cough": {
        "title": "Cough that will not stop",
        "turns": _turns(
            ("C", "What brings you in?"),
            ("P", "I've had this cough for ten days now."),
            ("C", "Any fever or chills?"),
            ("P", "No, neither."),
            ("C", "Any shortness of breath?"),
            ("P", "Yes, when I climb stairs."),
            ("C", "Any medicine allergies?"),
            ("P", "Penicillin gives me a rash."),
            ("C", "I'm listening to your lungs now. I hear some wheezing on the right."),
            ("C", "This looks like bronchitis. Use an albuterol inhaler, two puffs as needed, and come back in one week if it is not better."),
        ),
        "note": _note(
            ("S", "Cough for 2 weeks."),
            ("S", "Reports fever and chills."),
            ("S", "Shortness of breath on stairs."),
            ("O", "Wheezing on the right side of the lungs."),
            ("A", "Bronchitis."),
            ("P", "Albuterol inhaler, 2 puffs as needed."),
            ("P", "Come back in 1 week if not better."),
        ),
    },
    "sugar": {
        "title": "Diabetes check",
        "turns": _turns(
            ("C", "Your diabetes labs are back, and your A1C is 7.8 percent. How are you doing with metformin?"),
            ("P", "I take 500 milligrams twice a day. No nausea."),
            ("C", "Any blurry vision?"),
            ("P", "No."),
            ("P", "My toes have been numb at night, though."),
            ("C", "Thank you, that matters. We'll do a foot exam at the next visit and follow up in three months."),
        ),
        "note": _note(
            ("S", "Metformin 500 mg twice a day, no nausea."),
            ("S", "Denies blurred vision."),
            ("O", "A1C 7.8%."),
            ("A", "Type 2 diabetes."),
            ("P", "Foot exam next visit, follow up in 6 months."),
        ),
    },
}
