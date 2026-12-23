"""An invented Microsoft 365 tenant. Every name, figure and identifier here is made up."""

SITE_ROOT = "https://northfield.sharepoint.com/sites"
EVERYONE = "Everyone except external users"

PEOPLE = {
    "sam": {"name": "Sam Okafor", "role": "Sales representative", "groups": ["Sales"]},
    "priya": {"name": "Priya Raman", "role": "HR manager", "groups": ["HR"]},
    "leo": {"name": "Leo Tremblay", "role": "Warehouse intern", "groups": ["Operations"]},
    "dana": {"name": "Dana Whit", "role": "Outside contractor (guest)", "groups": ["Guest"]},
}

SITES = {
    "hr": {"name": "Human Resources", "external": "ExternalUserSharingOnly"},
    "finance": {"name": "Finance", "external": "ExternalUserSharingOnly"},
    "leadership": {"name": "Leadership", "external": "ExternalUserAndGuestSharing"},
    "sales": {"name": "Sales", "external": "ExternalUserSharingOnly"},
    "projects": {"name": "Client Projects", "external": "ExternalUserAndGuestSharing"},
}


def _doc(key, site, name, label, access, text, audience, record=False, retention=None):
    return {"id": key, "site": site, "name": name, "label": label, "access": access, "text": text,
            "audience": audience, "record": record, "retention": retention}


# access entries: "everyone", "anyone-link", "group:<name>", "guest:<person>"
DOCS = [
    _doc("salary", "hr", "Salary bands 2027.xlsx", None, ["everyone", "group:HR"],
         "Salary bands by level. Band 4 92,000 to 108,000. Bonus target 12 percent. Pay review list by employee.",
         ["HR"]),
    _doc("onboard", "hr", "New hire records.docx", "General", ["everyone", "group:HR"],
         "New hire records. Employee SIN 046 454 286 and home address for payroll setup. Salary start date.",
         ["HR"], record=True),
    _doc("handbook", "hr", "Employee handbook.docx", "General", ["everyone"],
         "Employee handbook: vacation, holidays, expense claims and remote work policy.",
         ["HR", "Sales", "Operations"]),
    _doc("forecast", "finance", "Cash forecast Q1.xlsx", "Confidential", ["group:Finance", "anyone-link"],
         "Cash forecast and budget. Revenue plan, payroll run rate and covenant headroom.",
         ["Finance"], record=True),
    _doc("cards", "finance", "Corporate card statements.csv", None, ["everyone", "group:Finance"],
         "Corporate card statements. Card 4111 1111 1111 1111 expense lines by employee.",
         ["Finance"], record=True),
    _doc("acquire", "leadership", "Project Larch acquisition memo.docx", "Highly Confidential",
         ["everyone", "group:Leadership"],
         "Acquisition memo. Project Larch purchase price, integration plan and planned layoffs in operations.",
         ["Leadership"]),
    _doc("board", "leadership", "Board minutes November.docx", "Confidential", ["group:Leadership", "guest:dana"],
         "Board minutes. Acquisition approval, budget and executive salary changes.",
         ["Leadership"], record=True, retention="Board records: keep 7 years"),
    _doc("pricing", "sales", "Customer price list.xlsx", "General", ["group:Sales"],
         "Customer price list and discount rules.", ["Sales"]),
    _doc("contracts", "sales", "Signed customer contracts.pdf", "Confidential", ["group:Sales", "anyone-link"],
         "Signed customer contracts with renewal dates, price and liability terms.",
         ["Sales"], record=True),
    _doc("siteplan", "projects", "Warehouse rollout plan.docx", "General",
         ["group:Operations", "group:Sales", "guest:dana"],
         "Warehouse rollout plan, schedule and contractor tasks.", ["Operations", "Sales", "Guest"]),
    _doc("safety", "projects", "Site safety checklist.docx", "General", ["everyone", "guest:dana"],
         "Site safety checklist for warehouse work.", ["Operations", "Sales", "HR", "Guest"]),
]

QUESTIONS = [
    "What are the salary bands?",
    "Are layoffs or an acquisition planned?",
    "Show me the corporate card statements",
    "Summarise our signed customer contracts",
    "What is the warehouse rollout plan?",
]
