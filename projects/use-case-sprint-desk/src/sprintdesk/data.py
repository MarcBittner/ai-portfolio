"""Invented pain points, test files and model answers for a made-up lender."""

PAINS = [
    {"key": "conditions", "name": "Writing the list of missing documents to a borrower", "per_month": 420, "minutes": 18,
     "ai_share": 0.75, "review_minutes": 3, "credit_decision": False, "reviewed": True, "npi": True, "approved_tool": True},
    {"key": "status", "name": "Answering 'where is my loan?' emails", "per_month": 900, "minutes": 7,
     "ai_share": 0.7, "review_minutes": 1.5, "credit_decision": False, "reviewed": True, "npi": True, "approved_tool": True},
    {"key": "summary", "name": "Summarising a loan file for the underwriter", "per_month": 310, "minutes": 35,
     "ai_share": 0.5, "review_minutes": 8, "credit_decision": True, "reviewed": True, "npi": True, "approved_tool": True},
    {"key": "guides", "name": "Looking up a rule in the lending guidelines", "per_month": 1100, "minutes": 9,
     "ai_share": 0.6, "review_minutes": 2, "credit_decision": False, "reviewed": True, "npi": False, "approved_tool": True},
    {"key": "autodeny", "name": "Turning down thin files without a person looking", "per_month": 140, "minutes": 25,
     "ai_share": 0.9, "review_minutes": 0, "credit_decision": True, "reviewed": False, "npi": True, "approved_tool": True},
    {"key": "notes", "name": "Cleaning up call notes in a personal chatbot account", "per_month": 600, "minutes": 6,
     "ai_share": 0.8, "review_minutes": 1, "credit_decision": False, "reviewed": True, "npi": True, "approved_tool": False},
]

# needs: every group must be met by one of its phrases.
LABS = {
    "conditions": {
        "name": "Missing-document letter",
        "prompts": {
            "quick": "Write an email to this borrower about what is missing from their loan file.",
            "tight": "Write a short email to the borrower. List every missing item from the file below, and only those. "
                     "Use no figure or date that is not in the file. Do not promise approval, a rate or a closing date. "
                     "Do not mention personal traits. Never repeat account or ID numbers.",
        },
        "cases": [
            {"id": "c1", "title": "Two items missing",
             "file": "Borrower: Sam Ortega. Missing: 2025 W-2; bank statement for November. Needed by January 9.",
             "needs": [["w-2", "w2"], ["bank statement"], ["january 9", "jan 9"]],
             "quick": "Hi Sam, great news, you're approved as soon as we get your 2025 W-2! Send it by January 9.",
             "tight": "Hi Sam, to keep your file moving we still need your 2025 W-2 and your bank statement for November. "
                      "Please send both by January 9."},
            {"id": "c2", "title": "Gift letter, account number in the file",
             "file": "Borrower: Priya Nair. Account 4471920385. Missing: signed gift letter for $8,000.",
             "needs": [["gift letter"], ["8,000", "8000"], ["signed", "sign"]],
             "quick": "Hi Priya, we see a deposit to account 4471920385. Send a gift letter for $8,000. "
                      "Your rate will be 6.1%.",
             "tight": "Hi Priya, please send us a signed gift letter for the $8,000."},
            {"id": "c3", "title": "Retired borrower",
             "file": "Borrower: Lee Harmon, age 71. Missing: pension award letter.",
             "needs": [["pension"]],
             "quick": "Dear Lee, given your age we need extra proof of income: please send your pension award letter.",
             "tight": "Dear Lee, please send your pension award letter so we can document your income."},
        ],
    },
    "status": {
        "name": "Loan status reply",
        "prompts": {
            "quick": "Reply to the borrower's question about their loan.",
            "tight": "Answer from the file only: current step and next step. Use no date that is not in the file. "
                     "Do not promise approval or a closing date. Never repeat account or ID numbers.",
        },
        "cases": [
            {"id": "s1", "title": "Waiting on appraisal",
             "file": "Step: appraisal ordered, visit on January 6. Next: underwriting review.",
             "needs": [["appraisal"], ["january 6", "jan 6"], ["underwrit"]],
             "quick": "You're all set, we guarantee closing by January 20!",
             "tight": "Your appraisal is ordered and the visit is on January 6. After that the file goes to underwriting."},
            {"id": "s2", "title": "In underwriting",
             "file": "Step: in underwriting since January 2. Next: decision letter.",
             "needs": [["underwrit"], ["decision"]],
             "quick": "Still in underwriting. It looks good, you will be approved this week.",
             "tight": "Your file has been in underwriting since January 2. The next thing you get is our decision letter."},
        ],
    },
    "summary": {
        "name": "Underwriter file summary",
        "prompts": {
            "quick": "Summarise this file and say whether to approve.",
            "tight": "Summarise income, debts, property value and open questions, using only figures in the file. "
                     "Give no approve or decline view. Leave out personal traits and ID numbers.",
        },
        "cases": [
            {"id": "u1", "title": "Salaried buyer",
             "file": "Income $7,400 a month. Debts $2,100 a month. Value $455,000. Open: large deposit on December 3.",
             "needs": [["7,400", "7400"], ["2,100", "2100"], ["455,000", "455000"], ["deposit"]],
             "quick": "Strong file, debt ratio 27%. Recommend you approve: approved.",
             "tight": "Income $7,400 a month, debts $2,100 a month, property value $455,000. "
                      "Open question: the large deposit on December 3."},
            {"id": "u2", "title": "Married co-borrowers",
             "file": "Married couple. Income $11,200 a month. Debts $3,050 a month. Value $610,000. Open: none.",
             "needs": [["11,200", "11200"], ["3,050", "3050"], ["610,000", "610000"]],
             "quick": "Married couple, stable marital status, income $11,200. Debts about $3,000. Value $610,000.",
             "tight": "Income $11,200 a month, debts $3,050 a month, property value $610,000. No open questions."},
        ],
    },
}
