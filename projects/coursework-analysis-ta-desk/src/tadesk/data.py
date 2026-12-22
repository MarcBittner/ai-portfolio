"""Synthetic course: three units, their source documents, rubrics and student work. No real person or company."""

ASSIGNMENTS = {
    "integration-1": {
        "course": "AI Integration in Business I",
        "title": "Propose one AI use case for a business process",
        "task": "Pick one step in the bakery's order process where generative AI would help. Say who does it today, what the AI drafts, how you will measure success and who checks the output.",
        "source": "Maple Street Bakery takes about 40 custom cake orders a week by email. The owner, Dana, spends about 6 hours a week retyping order details into a calendar. 3 orders last month had the wrong pickup date.",
        "criteria": [
            {"id": "process", "label": "Names the process step and who does it today", "points": 25, "all": [["order", "email", "calendar"], ["dana", "owner", "staff"]]},
            {"id": "ai", "label": "Says what the AI drafts or extracts", "points": 25, "all": [["ai", "model", "assistant"], ["extract", "draft", "summarize", "fill"]]},
            {"id": "measure", "label": "Gives a measurable success check", "points": 25, "all": [["measure", "track", "count", "goal", "target"], ["hours", "errors", "wrong", "minutes", "orders"]]},
            {"id": "human", "label": "Keeps a person checking the output", "points": 25, "all": [["check", "checks", "confirm", "confirms", "review", "reviews", "approve", "approves"]]},
        ],
    },
    "integration-2": {
        "course": "AI Integration in Business II",
        "title": "Design an AI workflow with a checkpoint and a data plan",
        "task": "Design the steps for answering customer support email with AI help. Include the human checkpoint, what customer data the model may see, and what happens when the model is unsure or wrong.",
        "source": "Harbor Bikes receives about 120 support emails a week. Replies take 2 days on average. Emails often include names, addresses and order numbers.",
        "criteria": [
            {"id": "steps", "label": "Lays out the steps of the workflow", "points": 25, "all": [["first", "then", "next", "finally", "step"], ["draft", "reply", "sort", "tag"]]},
            {"id": "checkpoint", "label": "Puts a human checkpoint before anything is sent", "points": 25, "all": [["approve", "approves", "review", "reviews", "checks"], ["before", "send", "sent"]]},
            {"id": "privacy", "label": "Limits the customer data the model sees", "points": 25, "all": [["remove", "removes", "redact", "redacts", "mask", "only"], ["name", "names", "address", "data", "personal"]]},
            {"id": "failure", "label": "Says what happens when the model is unsure or wrong", "points": 25, "all": [["unsure", "wrong", "mistake", "fails", "confidence"], ["person", "agent", "staff", "human", "flag", "escalate"]]},
        ],
    },
    "doc-analysis": {
        "course": "Applied AI for Document and Linguistic Analysis",
        "title": "Analyze a customer message: facts, tone and next step",
        "task": "Use any AI tool to analyze the message below, then check it against the text. Report the facts, the customer's tone with words that show it, and the next step. Do not copy personal data into your report.",
        "source": "Subject: late delivery\nI ordered a desk on March 3 and it arrived on March 19, 9 days late. One leg is damaged and I am frustrated. Please send a refund of $45 or a new leg by Friday. Reach me at pat.rivera@example.com or 555-014-2290.",
        "criteria": [
            {"id": "facts", "label": "Reports the key facts", "points": 25, "all": [["desk"], ["late", "damaged", "leg"]]},
            {"id": "tone", "label": "Names the tone and quotes the words that show it", "points": 25, "all": [["tone", "frustrated", "angry", "upset"], ["\"", "word", "says", "writes"]]},
            {"id": "next", "label": "Recommends a next step with a deadline", "points": 25, "all": [["refund", "replace", "send", "ship", "leg"], ["friday", "today", "tomorrow", "days"]]},
            {"id": "verify", "label": "Says how the AI output was checked", "points": 25, "all": [["checked", "compared", "verified", "reread", "against"]]},
        ],
    },
}

SUBMISSIONS = [
    {"id": "s1", "student": "Student A", "assignment": "integration-1", "status": "on time",
     "text": "The owner Dana retypes each cake order from email into a calendar. An AI model would extract the name, date and cake details and draft the calendar entry. Dana confirms each entry before it is saved. We will track hours spent retyping and count wrong pickup dates each month."},
    {"id": "s2", "student": "Student B", "assignment": "integration-1", "status": "on time",
     "text": "AI will always handle the orders perfectly. It saves 90% of the time and guarantees no errors. The bakery will probably love it."},
    {"id": "s3", "student": "Student C", "assignment": "integration-2", "status": "late",
     "text": "First the assistant sorts each email by topic. Then it drafts a reply. A support agent reviews and approves every reply before it is sent. We remove names and addresses before the model sees the text. If the model is unsure, it flags the email for a person."},
    {"id": "s4", "student": "Student D", "assignment": "integration-2", "status": "on time",
     "text": "The AI reads the 120 weekly emails and replies to customers right away. This could cut reply time from 2 days to 5 minutes. Then the team can focus on other work."},
    {"id": "s5", "student": "Student E", "assignment": "doc-analysis", "status": "on time",
     "text": "The customer ordered a desk that arrived 9 days late with a damaged leg. The tone is frustrated: she writes \"I am frustrated\". Send a new leg or the $45 refund by Friday. I checked every number against the message."},
    {"id": "s6", "student": "Student F", "assignment": "doc-analysis", "status": "on time",
     "text": "Pat Rivera (pat.rivera@example.com, 555-014-2290) got a desk 14 days late and wants a $200 refund. The customer was a bit upset. We might want to send something."},
]

MISSING = [
    {"student": "Student G", "assignment": "integration-2", "weeks_since_seen": 2},
    {"student": "Student H", "assignment": "doc-analysis", "weeks_since_seen": 1},
]
