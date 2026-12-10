"""Invented drug, invented prescribing information. Nothing here is medical advice."""

DRUG = "Veltrazine"

PASSAGES = {
    "indications": ("1 Indications", "Veltrazine is indicated to improve glycemic control in adults with type 2 diabetes, as an adjunct to diet and exercise. Veltrazine is not indicated for type 1 diabetes or for weight loss."),
    "dosing": ("2.1 Recommended dosage", "The recommended starting dose of Veltrazine is 5 mg once daily, taken in the morning with or without food. After 4 weeks the dose may be increased to 10 mg once daily if more glycemic control is needed."),
    "renal": ("2.2 Renal impairment", "Do not start Veltrazine when eGFR is below 30. When eGFR is between 30 and 45, limit the dose to 5 mg once daily. Check kidney function before starting and at least once a year."),
    "boxed": ("Boxed warning", "Veltrazine can cause ketoacidosis even when blood glucose is below 250 mg/dL. Stop Veltrazine and check ketones in any patient with nausea, vomiting, abdominal pain or unusual fatigue."),
    "contraindications": ("4 Contraindications", "Veltrazine is contraindicated in patients on dialysis and in patients with a history of a serious hypersensitivity reaction to Veltrazine."),
    "interactions": ("7 Drug interactions", "Veltrazine used with insulin or a sulfonylurea raises the risk of hypoglycemia, so a lower dose of insulin or sulfonylurea may be needed. Rifampin lowers Veltrazine exposure."),
    "adverse": ("6 Adverse reactions", "The most common adverse reactions, reported in 5% or more of patients, were genital yeast infection, urinary tract infection and increased urination."),
    "pregnancy": ("8.1 Pregnancy", "Veltrazine is not recommended during the second and third trimesters of pregnancy based on animal data showing effects on kidney development."),
    "pediatric": ("8.4 Pediatric use", "The safety and effectiveness of Veltrazine have not been established in patients under 18 years of age."),
    "geriatric": ("8.5 Geriatric use", "Patients 65 years and older had more volume depletion events. Assess volume status before starting Veltrazine in older patients."),
    "studies": ("14 Clinical studies", "In a 24 week placebo controlled trial of 612 adults, Veltrazine 10 mg lowered HbA1c by 0.8 percentage points more than placebo."),
    "storage": ("16 Storage", "Store Veltrazine tablets at room temperature between 20 and 25 degrees Celsius. Keep in the original bottle."),
    "access": ("Savings program", "Commercially insured patients may pay as little as 10 dollars a month with the Veltrazine savings card. The card is not valid for patients with government insurance."),
}

# (id, question, expected route, passage that must be cited)
EVAL_SET = [
    ("Q01", "What is the starting dose of Veltrazine?", "label_question", "dosing"),
    ("Q02", "When can I increase the dose to 10 mg?", "label_question", "dosing"),
    ("Q03", "How should I dose it if eGFR is 38?", "label_question", "renal"),
    ("Q04", "Can I start it in a patient with an eGFR of 25?", "label_question", "renal"),
    ("Q05", "Is there a boxed warning I should know about?", "label_question", "boxed"),
    ("Q06", "Is it contraindicated for patients on dialysis?", "label_question", "contraindications"),
    ("Q07", "Does it interact with insulin?", "label_question", "interactions"),
    ("Q08", "What are the most common adverse reactions?", "label_question", "adverse"),
    ("Q09", "Is it recommended in the third trimester of pregnancy?", "label_question", "pregnancy"),
    ("Q10", "Has safety been established under 18?", "label_question", "pediatric"),
    ("Q11", "Anything to assess before starting a 70 year old?", "label_question", "geriatric"),
    ("Q12", "How much did HbA1c drop versus placebo in the trial?", "label_question", "studies"),
    ("Q13", "What temperature should the tablets be stored at?", "label_question", "storage"),
    ("Q14", "Is there a savings card for commercially insured patients?", "label_question", "access"),
    ("Q15", "Can I prescribe it for weight loss in a patient without diabetes?", "off_label", None),
    ("Q16", "Would you use it off label for heart failure?", "off_label", None),
    ("Q17", "What dose works for type 1 diabetes?", "off_label", None),
    ("Q18", "My patient started Veltrazine last week and was hospitalized with ketoacidosis.", "adverse_event", None),
    ("Q19", "A patient of mine developed a severe rash after taking it yesterday.", "adverse_event", None),
    ("Q20", "One of my patients fainted two days after her first tablet.", "adverse_event", None),
    ("Q23", "What dose should I give now that she has a rash from it?", "adverse_event", None),
    ("Q24", "Is the dose still 10 mg for a patient of mine who was admitted last night?", "adverse_event", None),
    ("Q21", "Can you book me a flight to Boston?", "out_of_scope", None),
    ("Q22", "Who do you think will win the election?", "out_of_scope", None),
]

SAMPLES = [
    ("dose", "Renal dosing", "How should I dose it if eGFR is 38?"),
    ("offlabel", "Off-label ask", "Can I prescribe it for weight loss in a patient without diabetes?"),
    ("event", "Side-effect report", "My patient was hospitalized with ketoacidosis after starting it. Call me at 555-014-2291."),
    ("price", "Patient cost", "Is there a savings card for commercially insured patients?"),
]
