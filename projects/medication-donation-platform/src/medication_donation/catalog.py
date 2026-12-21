"""Deterministic synthetic drug catalogue: 2,000 SKUs across 50 generics, five forms and eight strengths."""

DRUG_NAMES = [
    "Amoxicillin", "Amlodipine", "Atorvastatin", "Azithromycin", "Bisoprolol",
    "Bumetanide", "Bupropion", "Carvedilol", "Cefuroxime", "Cetirizine",
    "Ciprofloxacin", "Clopidogrel", "Clotrimazole", "Colchicine", "Cyclobenzaprine",
    "Doxycycline", "Duloxetine", "Enalapril", "Escitalopram", "Famotidine",
    "Fluconazole", "Furosemide", "Gabapentin", "Glipizide", "Hydrochlorothiazide",
    "Ibuprofen", "Insulin Glargine", "Isosorbide", "Lamotrigine", "Levothyroxine",
    "Lisinopril", "Losartan", "Metformin", "Methocarbamol", "Methylprednisolone",
    "Metoprolol", "Montelukast", "Naproxen", "Omeprazole", "Ondansetron",
    "Pantoprazole", "Paroxetine", "Polyethylene Glycol", "Prednisone", "Propranolol",
    "Rosuvastatin", "Sertraline", "Simvastatin", "Spironolactone", "Tamsulosin",
]
FORMS = ["tablet", "capsule", "oral solution", "injection", "inhaler"]
STRENGTHS = ["5 mg", "10 mg", "20 mg", "25 mg", "40 mg", "50 mg", "100 mg", "250 mg"]
RECALLED_NUMBERS = {41, 733, 1502}


def generate() -> list[dict]:
    rows = []
    n = 0
    for drug in DRUG_NAMES:
        for form in FORMS:
            for strength in STRENGTHS:
                n += 1
                rows.append(
                    {
                        "sku_id": f"SKU-{n:04d}",
                        "ndc": f"{10000 + n:05d}-{n % 1000:03d}-{(n % 97) + 10:02d}",
                        "name": drug,
                        "form": form,
                        "strength": strength,
                        "controlled": n % 23 == 0,
                        "cold_chain": n % 7 == 0,
                        "recalled": n in RECALLED_NUMBERS,
                    }
                )
    return rows
