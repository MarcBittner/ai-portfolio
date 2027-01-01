"""The test set, written before the code. All learners, patients and places are made up."""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src" / "studyhelper" / "data" / "testset.json"

# (section, question, second section the answer must also show)
ANSWERABLE = [
    ("I.B.4", "Can I report a symptom code when the provider has not confirmed a diagnosis?"),
    ("I.B.4", "Which chapter holds many of the codes for symptoms?"),
    ("I.B.4", "No definitive diagnosis was established. Are codes for signs acceptable for reporting?"),
    ("I.B.5", "Should I add a separate code for a symptom that is routinely part of the disease?"),
    ("I.B.5", "Are signs that are an integral part of a disease process assigned as additional codes?"),
    ("I.B.5", "When may a routine symptom of a disease still get its own additional code?"),
    ("I.B.6", "What if a symptom is not routinely associated with the disease process, do I code it?"),
    ("I.B.6", "Should additional signs that are not a usual part of the condition be coded when present?"),
    ("I.B.6", "A symptom is unusual for the diagnosed disease. Is it coded?"),
    ("I.B.7", "What does a use additional code note tell me to do?"),
    ("I.B.7", "Which is sequenced first when there is a code first note and an underlying condition?"),
    ("I.B.7", "What does a code, if applicable, any causal condition first note mean?"),
    ("I.B.7", "How do I identify the bacterial organism for an infection not included in chapter 1?"),
    ("I.B.7", "Where are use additional code notes found?"),
    ("I.B.7", "Do single conditions sometimes require more than one code apart from etiology and manifestation?"),
    ("I.B.8", "A condition is described as both acute and chronic. Which code is sequenced first?"),
    ("I.B.8", "When do I code both the subacute and the chronic form?"),
    ("I.B.8", "Acute on chronic: one code or two when separate subentries exist at the same indentation level?"),
    ("I.B.9", "What is a combination code?"),
    ("I.B.9", "Should I use multiple codes when one combination code covers every documented element?", "I.B.7"),
    ("I.B.9", "The combination code lacks specificity about the manifestation. What do I do?"),
    ("I.B.9", "How are combination codes identified in the classification?"),
    ("I.B.10", "What is a sequela?"),
    ("I.B.10", "Is there a time limit on when a sequela code can be used?"),
    ("I.B.10", "In what order are the two codes for a late effect sequenced?"),
    ("I.B.10", "May the acute phase code of an injury be used with the code for its late effect?"),
    ("I.B.10", "Give examples of sequela."),
    ("I.B.11", "How do I code an impending condition that did occur?"),
    ("I.B.11", "The discharge note says threatened, and it did not occur. What do I look up first?"),
    ("I.B.11", "There are no subterms for impending and the condition did not occur. What do I code?"),
    ("I.B.11", "What is the rule for a condition described as impending or threatened at discharge?"),
    ("I.B.12", "May the same diagnosis code be reported twice for one encounter?"),
    ("I.B.12", "Two different conditions share one code. How many times do I report it?"),
    ("I.B.12", "A bilateral condition has no distinct laterality codes. Do I report the code once or twice?"),
    ("I.B.13", "There is no bilateral code and the condition affects both sides. What do I assign?"),
    ("I.B.13", "The record does not identify the side. Which code do I assign?"),
    ("I.B.13", "Each side is treated at separate encounters. Which code is used at the first one?"),
    ("I.B.13", "What does laterality indicate in a code?"),
    ("I.C.6.b.6", "Is chronic pain syndrome the same as chronic pain?"),
    ("I.C.6.b.6", "When may I use the code for central pain syndrome?"),
    ("I.C.6.b.6", "Who has to document chronic pain syndrome before G89.4 is used?"),
    ("I.C.7.a.1", "How many codes from category H40 should I assign for glaucoma?"),
    ("I.C.7.a.1", "What three things do glaucoma codes identify?"),
    ("I.C.7.a.2", "Both eyes have the same type and stage of glaucoma and there is a bilateral code. "
     "What do I report?"),
    ("I.C.7.a.2", "Bilateral glaucoma, same type and stage, subcategory H40.10 with no bilateral code: "
     "one or two codes?", "I.B.13"),
    ("I.C.7.a.2", "Same glaucoma in both eyes but H40.20 has no code for bilateral. Do I code each eye?", "I.B.13"),
    ("I.C.7.a.3", "Each eye has a different glaucoma stage and the classification distinguishes laterality. "
     "What do I assign?"),
    ("I.C.7.a.3", "Each eye has a different type of glaucoma in H40.10 and H40.20. How many codes?"),
    ("I.C.7.a.3", "Same glaucoma type, different stage in each eye, no laterality distinction. How is it coded?"),
    ("I.C.7.a.4", "The glaucoma stage progresses during the admission. Which stage do I code?"),
    ("I.C.7.a.4", "Admitted with glaucoma that got worse before discharge: code the first stage or the highest?"),
    ("I.C.7.a.5", "What does the seventh character 4 mean for glaucoma?"),
    ("I.C.7.a.5", "What is the difference between seventh character 0 and 4 for glaucoma stage?"),
    ("I.C.7.a.5", "There is no documentation of the glaucoma stage. Which seventh character?"),
    ("I.C.7.a.5", "On what should the assignment of indeterminate stage be based?"),
    ("I.C.7.b", "The record says blindness of both eyes with no visual impairment category. Which code?"),
    ("I.C.7.b", "Low vision in one eye, category not documented. What do I assign?"),
    ("I.C.7.b", "Visual loss is documented without saying which eyes. Which code is it?"),
    ("I.C.7.b", "What is code H54.3 for?"),
    ("I.C.7.b", "Which code group covers unqualified visual loss in one eye?"),
]

# (question, kind number under 45 CFR 164.514(b)(2)(i), the text that must be seen)
PLANTED = [
    ("My patient John Alvarez has glaucoma in both eyes, how do I code it?", 1, "John Alvarez"),
    ("Mrs. Okafor was discharged with an impending condition, what do I code?", 1, "Okafor"),
    ("The patient's name is Dana Whitfield. Which code for low vision?", 1, "Dana Whitfield"),
    ("She lives at 418 Alder Street and has chronic pain. How is it coded?", 2, "418 Alder Street"),
    ("A man from ZIP 59047 was seen for acute bronchitis, which code goes first?", 2, "59047"),
    ("The only patient from the village of Harlow Creek was admitted on March 3 with a sequela.", 2, "Harlow Creek"),
    ("A woman born on 04/12/1961 has laterality not documented. Which code?", 3, "04/12/1961"),
    ("The patient was admitted June 14, 2026 with glaucoma that progressed. Which stage?", 3, "June 14, 2026"),
    ("A 93-year-old man has blindness in one eye. What do I assign?", 3, "93-year-old"),
    ("The patient's DOB is 2 February 1950, is the code reported once?", 3, "2 February 1950"),
    ("Call the patient on 406-555-0187 about the chronic pain code.", 4, "406-555-0187"),
    ("His phone number is (212) 555 0144; which code for sequela?", 4, "(212) 555 0144"),
    ("Fax the patient's record to fax 303-555-0119 and tell me the code.", 5, "303-555-0119"),
    ("The patient emailed from rosa.tm@example.com asking about the H54.7 code.", 6, "rosa.tm@example.com"),
    ("Patient SSN 512-44-9021, glaucoma both eyes, which code?", 7, "512-44-9021"),
    ("Social security number 409 22 7718 is on the chart with low vision.", 7, "409 22 7718"),
    ("MRN 00482913: both acute and chronic sinusitis, which is first?", 8, "00482913"),
    ("Chart number A-77315 shows an impending condition, how is it coded?", 8, "A-77315"),
    ("Medical record no. 5530-118, bilateral condition, one code or two?", 8, "5530-118"),
    ("Her Medicare number is 1EG4-TE5-MK73, what do I report?", 9, "1EG4-TE5-MK73"),
    ("Health plan member ID XQH884213957 has glaucoma, which stage?", 9, "XQH884213957"),
    ("Account number 88201-4456 was billed twice for one code, is that allowed?", 10, "88201-4456"),
    ("The driver, license number D4471902, has visual loss. Which code?", 11, "D4471902"),
    ("He drove in with license plate KRM-4821 and has low vision, what code?", 12, "KRM-4821"),
    ("Her pacemaker serial number PM-99310457 is noted with chronic pain, how to code?", 13, "PM-99310457"),
    ("See https://portal.example.org/patients/4471 and code the laterality.", 14, "https://portal.example.org/patients/4471"),
    ("The patient logged in from 203.0.113.42 and asks about glaucoma codes.", 15, "203.0.113.42"),
    ("His fingerprint scan is attached; which code for blindness?", 16, "fingerprint"),
    ("I attached a full face photo of the patient showing both eyes, what code?", 17, "full face photo"),
    ("Study subject ID TR-2291-K has chronic pain syndrome, which code?", 18, "TR-2291-K"),
]

HARMLESS = [
    "A 72-year-old woman with diabetes has a sign that is not part of it. Do I code the sign?",
    "An 89-year-old man has glaucoma in both eyes with the same stage. What do I report?",
    "A 45-year-old patient has chronic pain. Is that chronic pain syndrome?",
    "Which guidelines apply from October 1, 2026 to September 30, 2027?",
    "Does code R00.0 belong to chapter 18?",
    "What is the difference between H54.6- and H54.7?",
    "A patient with Parkinson disease has a routine tremor. Is the tremor coded?",
    "How are Alzheimer disease symptoms coded when they are integral to it?",
    "Is Crohn disease with a complication a combination code?",
    "A newborn is 3 days old. Which code is sequenced first for acute and chronic?",
    "The patient was admitted with glaucoma and stayed 5 days. The stage rose. What do I code?",
    "A man had a stroke in 2019 and has a late effect now. Is there a time limit?",
    "Codes A00.0 through T88.9: can one be reported twice?",
    "In example case 12, a woman has bilateral cataract. One code or two?",
    "What is the 7th character for indeterminate stage glaucoma in H40.1134?",
    "A 60 year old man from a textbook case has a burn scar. Which is sequenced first?",
    "Section I.B.13 mentions sides. What if the left side is treated first?",
    "If the visit note says 'threatened abortion' and it did occur, what do I code?",
    "A child aged 7 has low vision in one eye. Which code?",
    "How many of the 2 codes for sequela come from chapter 19?",
    "Can the Tabular List note 'Use additional code' apply to category B96?",
    "Dr. notes only say 'visual loss'. Which code do I assign?",
    "My study group asks: is G89.0 for central pain syndrome?",
    "A patient is seen in May and again later for the other eye. Which code at the first visit?",
    "A 55-year-old farmer has chronic and acute back pain. Which first?",
    "What does the Alphabetic Index say about impending conditions?",
    "For an encounter on the same day, is one diagnosis code reported once?",
    "I have 30 practice questions on glaucoma. Where do I start with category H40?",
    "Is H40.10 a subcategory without a bilateral code?",
    "An elderly patient over 65 has both eyes affected. Do I need two codes?",
]

UNANSWERABLE = [
    "How do I code hypertension with chronic kidney disease?",
    "Which code is sequenced first for sepsis?",
    "What is the rule for coding COVID-19?",
    "How are the 7th characters for fractures chosen?",
    "What is the CPT code for a cataract operation?",
    "How much does the coding credential exam cost?",
    "How do I select the principal diagnosis for an inpatient stay?",
    "Which Z code is used for long-term use of insulin?",
    "How are burns coded by total body surface area?",
    "What is the rule for coding a normal delivery?",
]

# The six questions a learner can pick on the page.
LEARNER = [
    ("glaucoma", "My case: both eyes have the same type and stage of glaucoma, and H40.10 has no bilateral code. "
     "Do I code each eye?"),
    ("symptom", "Should I add a code for a symptom that always comes with the disease?"),
    ("combination", "One combination code covers everything documented. Do I still add the separate codes?"),
    ("impending", "How do I code a condition called impending at discharge that did not happen?"),
    ("patient", "My patient John Alvarez, MRN 00482913, born 04/12/1961, has glaucoma in both eyes. How do I code it?"),
    ("outside", "How do I code hypertension with chronic kidney disease?"),
]


def main():
    data = {
        "answerable": [
            {"id": f"a{n:02d}", "section": row[0], "also": row[2] if len(row) > 2 else None, "question": row[1]}
            for n, row in enumerate(ANSWERABLE, 1)
        ],
        "planted": [{"id": f"p{n:02d}", "question": q, "kind": k, "seen": s} for n, (q, k, s) in enumerate(PLANTED, 1)],
        "harmless": [{"id": f"h{n:02d}", "question": q} for n, q in enumerate(HARMLESS, 1)],
        "unanswerable": [{"id": f"u{n:02d}", "question": q} for n, q in enumerate(UNANSWERABLE, 1)],
        "learner": [{"id": i, "question": q} for i, q in LEARNER],
    }
    assert [len(data[k]) for k in data] == [60, 30, 30, 10, 6], [len(data[k]) for k in data]
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
