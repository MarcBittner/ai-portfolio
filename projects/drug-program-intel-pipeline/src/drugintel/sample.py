"""Invented source records. Every company and drug here is made up."""

BATCHES = {
    "baseline": "Records already loaded",
    "weekly": "This week's feed",
    "broken": "A broken feed",
}

# (batch, source type, days ago, title, body)
DOCUMENTS = [
    ("baseline", "Trial registry", 90, "Study of QBX-210 in adults with obesity",
     "Sponsor: Quillon Bio. Intervention: QBX-210, a GLP-1 receptor agonist. Condition: obesity. "
     "Study type: Phase 1, multiple ascending dose."),
    ("baseline", "Press release", 80, "Harrowgate reports weight loss data",
     "Harrowgate Pharma today reported that tesupatide (HGP-77), a dual GIP and GLP-1 agonist, met its goal in a "
     "Phase 2 study in obesity. The company plans to start late-stage trials next year."),
    ("baseline", "Pipeline page", 60, "Lumen Ridge pipeline",
     "Lumen Ridge Therapeutics. LRT-9 (amylin receptor agonist): Phase 1 for chronic weight management."),
    ("baseline", "Trial registry", 75, "KBR-12 in KRAS G12C mutated NSCLC",
     "Sponsor: Kestrel Bridge Oncology. Intervention: KBR-12, a KRAS G12C inhibitor. Condition: NSCLC. "
     "Study type: Phase 2, single arm."),
    ("baseline", "Conference abstract", 70, "Early activity of zelvorasib",
     "Northvale Therapeutics presented first results for zelvorasib, a KRAS G12C inhibitor, from a Phase 3 trial "
     "in non-small cell lung cancer."),
    ("baseline", "Press release", 65, "Ostrel starts an EGFR exon 20 trial",
     "Ostrel Sciences announced that the first patient was dosed with OST-440, an EGFR exon 20 inhibitor, in a "
     "first-in-human study in non-small cell lung cancer."),
    ("baseline", "Pipeline page", 55, "Marlow Gate pipeline",
     "Marlow Gate Biologics. MGB-301, a TL1A antibody, is in Phase 2 for ulcerative colitis."),
    ("baseline", "Trial registry", 50, "Rivanekimab induction study",
     "Sponsor: Northvale Therapeutics. Intervention: rivanekimab, an IL-23 antibody. Condition: ulcerative colitis. "
     "Study type: Phase 3, placebo controlled."),

    ("weekly", "Press release", 6, "Northvale completes purchase of Quillon",
     "Northvale Therapeutics has completed its acquisition of Quillon Bio and all of its clinical programs."),
    ("weekly", "Trial registry", 5, "Vexaglutide Phase 2 dose ranging",
     "Sponsor: Northvale Therapeutics. Intervention: vexaglutide (formerly QBX-210), a GLP-1 receptor agonist. "
     "Condition: obesity. Study type: Phase 2, dose ranging."),
    ("weekly", "Press release", 4, "Harrowgate files tesupatide",
     "Harrowgate Pharma has submitted a marketing application for tesupatide, its GIP/GLP-1 medicine for chronic "
     "weight management."),
    ("weekly", "Conference abstract", 3, "A second TL1A antibody",
     "Cobalt Fen Bio described CFB-18, a TL1A antibody now in Phase 1 for ulcerative colitis."),
    ("weekly", "News item", 2, "Sector outlook",
     "Analysts expect heavy deal activity in metabolic disease this year. No company commented."),

    ("broken", "Trial registry", 1, "503 Service Unavailable",
     "The server is temporarily unable to service your request. Please try again later."),
    ("broken", "Press release", 1, "Just a moment...",
     "Checking your browser before accessing the site. Enable JavaScript and cookies to continue."),
    ("broken", "Pipeline page", 1, "Page not found",
     "The page you requested may have moved. Return to the home page."),
]

PROJECTS = [
    {"key": "obesity", "indication": "Obesity", "question": "Who is closest to market in obesity?"},
    {"key": "lung", "indication": "Non-small cell lung cancer",
     "question": "Which targeted lung cancer programs compete with ours?"},
    {"key": "colitis", "indication": "Ulcerative colitis",
     "question": "How crowded is TL1A and IL-23 in ulcerative colitis?"},
]
