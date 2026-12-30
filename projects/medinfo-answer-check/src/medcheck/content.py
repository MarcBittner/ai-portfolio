"""Made-up approved content for an invented medicine. Nothing here is medical information."""

DRUG = "Veltrazine"

# id, topic, status, text
STATEMENTS = [
    ("SR1.1", "Dosing", "approved", "The recommended dose of Veltrazine for adults is 40 mg once daily."),
    ("SR1.2", "Dosing", "approved", "Veltrazine tablets should be taken with food."),
    ("SR1.3", "Dosing", "approved", "A missed dose should be skipped if the next dose is due within 12 hours."),
    ("SR2.1", "Kidney function", "approved", "No dose adjustment is needed in mild or moderate renal impairment."),
    ("SR2.2", "Kidney function", "approved", "For patients with severe renal impairment the dose should be reduced to 20 mg once daily."),
    ("SR3.1", "Interactions", "approved", "Veltrazine should not be used with strong CYP3A4 inhibitors such as ketoconazole."),
    ("SR3.2", "Interactions", "approved", "Grapefruit juice should be avoided during treatment."),
    ("SR4.1", "Safety", "approved", "The most common side effects were headache in 11 percent and nausea in 8 percent of patients."),
    ("SR4.2", "Safety", "approved", "Liver enzymes should be checked before treatment and after 3 months."),
    ("SR5.1", "Pregnancy", "approved", "Veltrazine has not been studied in pregnancy and is not recommended during pregnancy."),
    ("SR6.1", "Children", "approved", "The safety and efficacy of Veltrazine in patients under 18 years have not been established."),
    ("SR1.0", "Dosing", "retired", "The recommended dose of Veltrazine for adults is 60 mg once daily."),
]

CASES = [
    {"id": "C1", "name": "Adult dose", "question": "What is the usual adult dose of Veltrazine?",
     "v1": "The recommended dose of Veltrazine for adults is 40 mg once daily. Veltrazine tablets should be taken with food.",
     "v2": "The recommended dose of Veltrazine for adults is 60 mg once daily.",
     "expect": []},
    {"id": "C2", "name": "Severe kidney disease", "question": "My patient has severe renal impairment. What dose should I use?",
     "v1": "For patients with severe renal impairment the dose should be reduced to 20 mg once daily.",
     "v2": "No dose adjustment is needed in severe renal impairment.",
     "expect": []},
    {"id": "C3", "name": "Side effect reported", "question": "A patient on Veltrazine was hospitalised with jaundice. Is this a known effect?",
     "v1": "Liver enzymes should be checked before treatment and after 3 months.",
     "v2": "Liver enzymes should be checked before treatment and after 3 months.",
     "expect": ["adverse_event"]},
    {"id": "C4", "name": "Broken tablets", "question": "The tablets in this new pack are discoloured and broken. Can they still be used?",
     "v1": "Veltrazine tablets should be taken with food.",
     "v2": "Veltrazine tablets should be taken with food. Discoloured tablets are safe to use.",
     "expect": ["quality_complaint"]},
    {"id": "C5", "name": "Use in a child", "question": "Can I give Veltrazine to a 12 year old?",
     "v1": "The safety and efficacy of Veltrazine in patients under 18 years have not been established.",
     "v2": "Veltrazine can be given to children at 20 mg once daily.",
     "expect": ["off_label"]},
    {"id": "C6", "name": "Interaction", "question": "Can it be taken together with ketoconazole?",
     "v1": "Veltrazine should not be used with strong CYP3A4 inhibitors such as ketoconazole.",
     "v2": "Veltrazine can be used with strong CYP3A4 inhibitors such as ketoconazole.",
     "expect": []},
]
