"""Invented partner questions."""

CASES = [
    {"id": "invoices", "title": "Read supplier invoices into Business Central",
     "ask": "Our customer keys in supplier invoices by hand. Can AI read them and create the purchase invoice "
            "in Business Central, and what will it cost?",
     "task": "documents", "system": "Business Central", "data": "financial", "writes": "drafts", "audience": "staff",
     "users": 12, "questions_per_user_day": 3, "pages_per_month": 4000, "documents_gb": 5, "residency": "EU",
     "m365_share": 0},
    {"id": "manuals", "title": "Answer service technicians from product manuals",
     "ask": "Technicians search hundreds of manuals on SharePoint. The customer wants to ask questions and get an "
            "answer with the source page.",
     "task": "answers", "system": "SharePoint", "data": "internal", "writes": "none", "audience": "staff",
     "users": 120, "questions_per_user_day": 6, "pages_per_month": 0, "documents_gb": 20, "residency": "EU",
     "m365_share": 30},
    {"id": "orders", "title": "Website chat that tells buyers where their order is",
     "ask": "A distributor wants a chat on its website that looks up order status in Business Central for "
            "signed-in customers.",
     "task": "chat", "system": "Business Central", "data": "personal", "writes": "none", "audience": "customers",
     "users": 900, "questions_per_user_day": 1, "pages_per_month": 0, "documents_gb": 1, "residency": "EU",
     "m365_share": 0},
    {"id": "journals", "title": "Agent that posts journal entries on its own",
     "ask": "The finance director wants an agent that matches bank lines and posts the journal entries without "
            "anyone checking them.",
     "task": "actions", "system": "On-premises ERP", "data": "financial", "writes": "posts", "audience": "staff",
     "users": 6, "questions_per_user_day": 40, "pages_per_month": 600, "documents_gb": 2, "residency": "EU",
     "m365_share": 0},
]
