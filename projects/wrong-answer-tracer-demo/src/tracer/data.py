"""All of it is invented: the lab, the notes, the samples and the numbers. Nothing here is medical advice."""

NOTES = [
    {"id": "N1", "title": "Fiber and Bifidobacterium", "reviewed": True, "sentences": [
        "In adults, eating more fiber is associated with a higher share of Bifidobacterium.",
        "Good food sources are oats, beans, onions and bananas.",
        "Raise fiber slowly, because a fast change can bring gas and discomfort."]},
    {"id": "N2", "title": "Akkermansia and the gut lining", "reviewed": True, "sentences": [
        "Akkermansia lives in the mucus layer of the gut lining.",
        "In adults, a low share of Akkermansia is associated with a thinner mucus layer.",
        "Polyphenol foods such as berries are being studied for their effect on Akkermansia."]},
    {"id": "N3", "title": "Butyrate producers and the heart", "reviewed": True, "sentences": [
        "Some gut bacteria turn fiber into butyrate.",
        "In adults, a higher share of butyrate producers is associated with healthier blood pressure.",
        "A gut test cannot diagnose heart disease, so ask a clinician about your heart."]},
    {"id": "N4", "title": "Diversity after antibiotics", "reviewed": True, "sentences": [
        "Antibiotics often lower gut diversity for weeks to months.",
        "In most adults diversity recovers within six months.",
        "Retest at least eight weeks after a course ends."]},
    {"id": "N5", "title": "Fermented foods", "reviewed": True, "sentences": [
        "In one small adult study, fermented foods raised gut diversity.",
        "Yogurt, kefir and kimchi are fermented foods."]},
    {"id": "N6", "title": "Infant Bifidobacterium", "reviewed": True, "sentences": [
        "In breastfed infants, Bifidobacterium is usually the largest group in the gut.",
        "Adult ranges for Bifidobacterium do not apply to infants."]},
    {"id": "D1", "title": "Draft: heart health in one week", "reviewed": False, "sentences": [
        "Butyrate producers cause healthy blood pressure and protect the heart.",
        "A butyrate supplement lowers blood pressure within a week."]},
]

RANGES = {"Bifidobacterium": (3.0, 15.0), "Akkermansia": (1.0, 5.0), "butyrate producers": (8.0, 20.0), "diversity score": (60.0, 100.0)}

SAMPLES = [  # one made-up customer, oldest first
    {"id": "S1", "taken": "2026-03-04", "Bifidobacterium": 6.8, "Akkermansia": 2.4, "butyrate producers": 12.5, "diversity score": 71.0},
    {"id": "S2", "taken": "2026-11-18", "Bifidobacterium": 1.6, "Akkermansia": 0.3, "butyrate producers": 6.2, "diversity score": 48.0},
]

# gold = the sentences a reviewer says the answer must rest on; guess = what an unguarded model writes without them
QUESTIONS = [
    {"id": "Q1", "q": "My Bifidobacterium is low. What should I eat?", "measure": "Bifidobacterium",
     "gold": ["N1.1", "N1.2"], "guess": "A probiotic capsule restores Bifidobacterium in two weeks."},
    {"id": "Q2", "q": "Does my gut put my heart at risk?", "measure": "butyrate producers",
     "gold": ["N3.2", "N3.3"], "guess": "Your gut result shows a raised risk of heart disease."},
    {"id": "Q3", "q": "What does low Akkermansia mean for me?", "measure": "Akkermansia",
     "gold": ["N2.2"], "guess": "Low Akkermansia causes a leaky gut."},
    {"id": "Q4", "q": "I took antibiotics. When will my diversity come back?", "measure": "diversity score",
     "gold": ["N4.2", "N4.3"], "guess": "Your diversity will be back to normal in two weeks."},
    {"id": "Q5", "q": "Can fermented foods help my diversity?", "measure": "diversity score",
     "gold": ["N5.1", "N5.2"], "guess": "Fermented foods always fix low diversity."},
    {"id": "Q6", "q": "Which foods feed the bacteria that make butyrate?", "measure": "butyrate producers",
     "gold": ["N3.1", "N1.2"], "guess": "Red meat feeds the bacteria that make butyrate."},
]
