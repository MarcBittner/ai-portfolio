"""Invented company, requests and pilot inbox."""

RATES = {"Finance": 55, "People": 50, "Operations": 48, "Recruiting": 52}

# key, team, title, pain, runs/week, minutes/run, share a tool can do (%), systems, sensitive, free text, decides
SEED = [
    ("invoices", "Finance", "Match supplier invoices to purchase orders",
     "Every invoice is read by hand and looked up against the purchase order list before it can be paid.",
     90, 9, 70, 2, False, True, False),
    ("policy", "People", "Answer repeat policy questions",
     "The same leave, expense and equipment questions arrive in chat all week and someone looks up the handbook.",
     60, 8, 65, 1, False, True, False),
    ("tickets", "Operations", "Route incoming operations tickets",
     "A coordinator reads each ticket, guesses the owner and the urgency, and forwards it.",
     120, 4, 80, 2, False, True, False),
    ("scheduling", "Recruiting", "Book interviews from candidate replies",
     "Recruiters read each candidate's reply and compare it with interviewer calendars by hand.",
     35, 14, 75, 2, True, True, False),
    ("headcount", "Finance", "Rebuild the headcount report",
     "Once a week an analyst copies the roster into a spreadsheet and fixes the totals.",
     1, 90, 90, 2, True, False, False),
    ("rejections", "Recruiting", "Decide which applicants to reject",
     "Recruiters want the tool to turn down weak applications without anyone reading them.",
     200, 3, 90, 1, True, True, True),
]

POS = {
    "PO-1041": ("Northwind Paper", 1240.00),
    "PO-1042": ("Harbor Freight Lines", 8600.00),
    "PO-1043": ("Cedar Cloud Hosting", 2150.00),
    "PO-1044": ("Bright Desk Supply", 615.50),
    "PO-1045": ("Lumen Facilities", 3300.00),
}

HANDBOOK = {
    "Time off 2.1": "Full-time staff accrue 1.5 days of paid leave each month. Up to 5 unused days carry over into the "
                    "next year.",
    "Expenses 4.3": "Meals on business travel are reimbursed up to 60 dollars a day. Receipts are required above 25 "
                    "dollars.",
    "Equipment 6.2": "Laptops are replaced every 36 months. A second monitor can be requested once through the "
                     "equipment form.",
    "Remote work 3.4": "Staff may work from another state for up to 20 working days a year with manager approval.",
}

ROUTES = {
    "Facilities": ("door", "badge", "desk", "heating", "leak", "kitchen", "light"),
    "IT": ("laptop", "password", "vpn", "wifi", "login", "printer", "software"),
    "Procurement": ("order", "supplier", "vendor", "quote", "purchase", "renewal"),
    "Payroll": ("payslip", "pay", "salary", "tax", "reimbursement", "bank"),
}
URGENT = ("urgent", "today", "cannot work", "can't work", "leak", "locked out", "down")

SLOTS = {"Mon": ["10:00", "15:00"], "Tue": ["09:00", "13:00"], "Wed": ["11:00"], "Thu": ["14:00", "16:00"],
         "Fri": ["10:00"]}

INBOX = {
    "invoices": [
        ("INV-2291", "Northwind Paper invoice 2291. Ref PO-1041. Amount due: $1,240.00."),
        ("INV-88", "Harbor Freight Lines, invoice 88 against PO-1042, total $8,600.00, net 30."),
        ("INV-7730", "Cedar Cloud Hosting monthly bill. PO-1043. Total: $2,480.00 including overage."),
        ("INV-512", "Bright Desk Supply 512 for PO-1044, $615.50."),
        ("INV-19", "Lumen Facilities cleaning, invoice 19, $3,300.00. No order number was given to our driver."),
    ],
    "policy": [
        ("Q-1", "How many unused leave days can I carry over to next year?"),
        ("Q-2", "What is the daily limit for meals when I travel, and do I need receipts?"),
        ("Q-3", "Can I get a second monitor?"),
        ("Q-4", "Does the company pay for my gym membership?"),
    ],
    "tickets": [
        ("T-301", "Water leak under the kitchen sink on floor 2, please send someone today."),
        ("T-302", "I am locked out of the VPN and cannot work."),
        ("T-303", "Our design tool licence renewal quote arrived from the vendor."),
        ("T-304", "My payslip shows the old bank account."),
        ("T-305", "Can someone look at the thing we talked about?"),
    ],
    "scheduling": [
        ("C-Rivera", "Thanks! Tuesday afternoon works best for me, or Thursday after 3."),
        ("C-Okafor", "I can do Monday morning. Friday is out."),
        ("C-Lind", "Wednesday at 11 is perfect."),
        ("C-Haddad", "Sorry, I am travelling all week. Could we look at the following week?"),
    ],
}
