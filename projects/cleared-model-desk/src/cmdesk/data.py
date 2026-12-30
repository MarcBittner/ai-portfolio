"""Made-up people, articles, models, tools and one month of usage."""

LABELS = ["public", "internal", "cui", "cui-export"]
LABEL_NAMES = {"public": "Public", "internal": "Internal", "cui": "CUI", "cui-export": "CUI, export controlled"}

PEOPLE = {
    "dana": {"name": "Dana, design engineer", "team": "Engineering", "us_person": True, "cui_training": True, "groups": ["all", "engineering"]},
    "sam": {"name": "Sam, operations lead", "team": "Operations", "us_person": True, "cui_training": False, "groups": ["all", "operations"]},
    "lee": {"name": "Lee, visiting contractor (not a US person)", "team": "Contractors", "us_person": False, "cui_training": False, "groups": ["all"]},
}

MODELS = [
    {"id": "public-chat", "name": "Public chatbot", "max_label": "public", "usd_per_mtok": 0.0, "strength": 2},
    {"id": "onprem", "name": "On-premises model", "max_label": "cui-export", "usd_per_mtok": 1.2, "strength": 2},
    {"id": "cloud-api", "name": "Commercial cloud API", "max_label": "internal", "usd_per_mtok": 3.0, "strength": 3},
    {"id": "gov-cloud", "name": "Government cloud model", "max_label": "cui", "usd_per_mtok": 9.0, "strength": 3},
]

ARTICLES = [
    {"id": "KB-01", "title": "Travel and expense rules", "label": "internal", "group": "all", "owner": "Finance", "reviewed": "2026-11-02",
     "text": "Book travel at least 14 days ahead. Meals are reimbursed up to 75 dollars a day. File expenses within 30 days of the trip."},
    {"id": "KB-02", "title": "New laptop setup", "label": "internal", "group": "all", "owner": "IT", "reviewed": "2026-10-20",
     "text": "A new laptop is enrolled in device management on day one. Sign in with single sign-on and a hardware security key. Local admin rights need a ticket."},
    {"id": "KB-03", "title": "Company overview for visitors", "label": "public", "group": "all", "owner": "Marketing", "reviewed": "2026-09-15",
     "text": "The company builds rugged field equipment with software and sensors. Visitors sign in at the front desk and wear a badge."},
    {"id": "KB-04", "title": "Handling CUI", "label": "internal", "group": "all", "owner": "Security", "reviewed": "2026-12-01",
     "text": "Mark CUI at the top of every page. Send CUI only to approved systems inside the boundary. Never paste CUI into a public chatbot."},
    {"id": "KB-05", "title": "Unit A battery thermal test", "label": "cui", "group": "engineering", "owner": "Hardware", "reviewed": "2026-12-10",
     "text": "CUI. The Unit A battery pack reached 61 degrees Celsius in the thermal chamber test. The limit is 65 degrees. Retest after the new vent is fitted."},
    {"id": "KB-06", "title": "Unit A optics drawing notes", "label": "cui-export", "group": "engineering", "owner": "Optics", "reviewed": "2026-11-28",
     "text": "CUI//SP-EXPT. The Unit A optics waveguide tolerance is 12 microns. Drawings are released only to trained US persons."},
    {"id": "KB-07", "title": "Line 2 assembly work instruction", "label": "internal", "group": "operations", "owner": "Operations", "reviewed": "2026-02-03",
     "text": "Line 2 assembly torques the housing screws to 0.6 newton metres. A second person checks the seal before the unit leaves the line."},
    {"id": "KB-08", "title": "Which AI tools may I use", "label": "internal", "group": "all", "owner": "AI platform", "reviewed": "2026-12-18",
     "text": "Use the public chatbot for public text only. Use the commercial cloud API for internal work. CUI goes to the government cloud model or the on-premises model."},
]

# (name, seats paid, people active last month, dollars a month, what else does the job)
TOOLS = [
    ("Company chat assistant", 80, 61, 2400, ""),
    ("Code assistant", 30, 26, 1140, ""),
    ("Meeting note taker", 80, 11, 1600, "Company chat assistant"),
    ("Standalone document summariser", 25, 9, 500, "Company chat assistant"),
    ("Spreadsheet formula add-in", 40, 5, 320, ""),
]

# (team, headcount, people using AI, requests, blocked, dollars)
MONTH = [
    ("Engineering", 45, 38, 2140, 31, 612.40),
    ("Operations", 32, 9, 180, 22, 21.70),
    ("Business", 20, 14, 640, 6, 88.10),
    ("Contractors", 8, 3, 55, 12, 4.90),
]
