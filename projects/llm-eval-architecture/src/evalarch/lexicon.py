"""Clinical vocabulary shared by the generator, the candidates and the judge."""

DIAGNOSES = [
    "community-acquired pneumonia", "urinary tract infection", "hypertension", "type 2 diabetes",
    "asthma", "streptococcal pharyngitis", "knee sprain", "depressive disorder",
]
DRUGS = [
    "amoxicillin", "nitrofurantoin", "lisinopril", "metformin", "salbutamol", "ibuprofen", "sertraline",
    "atorvastatin", "levothyroxine", "warfarin", "omeprazole",
]
ALLERGENS = ["codeine", "sulfa", "latex", "aspirin"]
NEGATIONS = {"no", "none", "denies", "without", "not"}
TERMS = [t.lower() for t in DIAGNOSES + DRUGS + ALLERGENS]
