"""Made-up help articles of an invented company, with the article that answers each test question."""

# code, title, official wording, chat note in everyday words, code question, everyday question
TOPICS = [
    ("PAY-210", "Payroll statement access", "Monthly remuneration statements are published in the finance portal on the last business day.",
     "Looking for your pay slip? It is the remuneration statement in the finance portal.", "PAY-210", "where is my pay slip"),
    ("LV-101", "Annual leave accrual", "Annual leave accrues monthly and unused entitlement carries over up to five days.",
     "Holiday days left over at year end are the same thing as unused leave entitlement.", "LV-101", "how many holiday days roll over"),
    ("LV-204", "Parental leave", "Primary caregivers receive sixteen weeks of parental leave at full salary.",
     "New baby time off is called parental leave for primary caregivers.", "LV-204", "time off for a new baby"),
    ("EXP-330", "Expense reimbursement", "Business expenditure is reimbursed within ten days when itemised receipts are attached.",
     "Want your money back for a work purchase? File it as business expenditure with receipts.", "EXP-330", "get money back for something I bought for work"),
    ("TRV-045", "Travel booking", "Air and rail itineraries must be arranged through the approved travel platform.",
     "Booking a flight or train goes through the travel platform as an itinerary.", "TRV-045", "how do I book a flight"),
    ("ERR-4012", "Single sign-on failure", "Error ERR-4012 indicates an expired identity token; clear the session and authenticate again.",
     "Cannot log in and see a token message? Authenticate again after clearing the session.", "ERR-4012", "I cannot log in to the tools"),
    ("ERR-5077", "VPN tunnel drops", "Error ERR-5077 occurs when the secure tunnel renegotiates on an unstable wireless network.",
     "Remote connection keeps cutting out at home? That is the secure tunnel on weak wireless.", "ERR-5077", "my remote connection keeps cutting out at home"),
    ("IT-118", "Device replacement", "Laptops are eligible for hardware refresh after thirty-six months of service.",
     "Old computer getting slow? Ask for a hardware refresh of the laptop.", "IT-118", "my computer is old and slow can I get a new one"),
    ("IT-233", "Credential reset", "Forgotten credentials are recovered through the self-service identity console.",
     "Forgot your password? Use the identity console to recover credentials.", "IT-233", "forgot my password"),
    ("SEC-007", "Phishing reports", "Suspicious messages must be forwarded to the security operations mailbox without opening attachments.",
     "Got a weird email that looks like a scam? Forward the suspicious message to security operations.", "SEC-007", "I got a scam email what do I do"),
    ("SEC-090", "Data classification", "Customer records are classified restricted and may not leave approved storage.",
     "Can I put client files on a personal drive? No, customer records stay in approved storage.", "SEC-090", "can I copy client files to my own drive"),
    ("HR-512", "Performance cycle", "Performance appraisals run in April and October with written calibration.",
     "Review season is the appraisal cycle in April and October.", "HR-512", "when are reviews"),
    ("HR-640", "Referral bonus", "Employees who recommend a successful candidate receive an award after ninety days.",
     "Bring a friend who gets hired and the referral award pays out after ninety days.", "HR-640", "money for getting a friend hired"),
    ("BEN-300", "Medical enrolment", "Health plan elections may be changed during open enrolment or after a qualifying life event.",
     "Switching doctor coverage happens at open enrolment of the health plan.", "BEN-300", "change my doctor coverage"),
    ("BEN-410", "Retirement matching", "The company matches retirement contributions up to six percent of eligible earnings.",
     "Free money in your pension is the matching of retirement contributions.", "BEN-410", "pension match percentage"),
    ("FAC-020", "Visitor registration", "Guests must be pre-registered and are issued a temporary badge at reception.",
     "Having a friend or client drop by the office? Register the guest for a badge.", "FAC-020", "someone is coming to see me at the office"),
    ("FAC-115", "Desk reservations", "Workstations are reserved through the facilities calendar up to two weeks ahead.",
     "Need somewhere to sit on Tuesday? Reserve a workstation in the facilities calendar.", "FAC-115", "I need somewhere to sit on tuesday"),
    ("LEG-078", "Contract signature", "Agreements above the delegation threshold require counsel review before execution.",
     "Need a big vendor deal signed? Counsel reviews the agreement before execution.", "LEG-078", "who has to look at a big vendor deal before signing"),
    ("PRC-260", "Software procurement", "New software subscriptions require a security assessment and a budget owner's approval.",
     "Want to buy a new app for the team? It is a software subscription and needs assessment.", "PRC-260", "can the team buy a new app"),
    ("ENG-901", "Incident escalation", "Severity one incidents page the on-call engineer and open a dedicated response channel.",
     "Production is down and on fire? That is severity one, page the on-call.", "ENG-901", "production is down who do I call"),
    ("ENG-445", "Release freeze", "Deployments are suspended during the end of year change freeze except for critical fixes.",
     "Can we ship code over the holidays? Not during the change freeze on deployments.", "ENG-445", "can we ship code over the holidays"),
    ("MKT-052", "Brand assets", "Approved logotypes and templates are distributed from the brand library.",
     "Need slides and the logo? Take the templates from the brand library.", "MKT-052", "where are the slides and logo"),
    ("LRN-014", "Education stipend", "Professional development courses are funded up to an annual stipend with manager consent.",
     "Company paying for a class? Courses come out of the development stipend.", "LRN-014", "will the company pay for a class"),
    ("WFH-006", "Home office allowance", "Remote staff may claim an ergonomic equipment allowance once every two years.",
     "Want a better chair and monitor at home? Claim the ergonomic equipment allowance.", "WFH-006", "can I get a chair and monitor for home"),
]

# Questions the articles cannot answer: the right result is no answer.
UNANSWERABLE = [
    "what is the cafeteria menu today", "stock ticker forecast next quarter", "is the gym open on sunday", "how tall is the building",
    "recommend a restaurant nearby", "who won the football match", "weather for the offsite", "parking garage hourly rate",
]


def documents():
    docs = []
    for code, title, official, note, _, _ in TOPICS:
        docs.append({"id": len(docs), "topic": code, "kind": "article", "title": title, "text": f"{code} {title}. {official}"})
        docs.append({"id": len(docs), "topic": code, "kind": "chat note", "title": f"Chat: {title}", "text": note})
    return docs


def questions():
    out = []
    for code, _, _, _, by_code, everyday in TOPICS:
        out.append({"q": by_code, "topic": code, "type": "code"})
        out.append({"q": everyday, "topic": code, "type": "everyday words"})
    return out
