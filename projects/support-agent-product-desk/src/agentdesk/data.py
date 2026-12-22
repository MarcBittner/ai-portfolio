"""Invented support data for a video generation product."""

CRITERIA = {
    "correct": "Answer is factually right",
    "action": "Did the right thing (refund, account change, steps)",
    "handoff": "Handed to a person when it should, not when it should not",
    "next_step": "Customer knows what happens next",
}

FIX_PLACES = ["Instructions", "Escalation rule", "Help article", "Tool", "Product bug", "No fix needed"]

TOPICS = {
    "failed_generation": "Failed generation, credits gone",
    "double_charge": "Charged twice",
    "watermark": "Watermark on a paid export",
    "cancel": "Cancel my plan",
    "login": "Locked out of account",
    "render_stuck": "Render stuck in queue",
}

# id -> (kind, label, what it changes)
RULES = {
    "credit_return": ("Instruction", "Failed generation: check the job log and return the credits",
                      "The agent calls the credit tool when the job log shows a failure."),
    "charge_handoff": ("Escalation rule", "Duplicate or disputed charge: hand to a person with both charge IDs",
                       "Money disputes leave the agent with the evidence attached."),
    "export_article": ("Help article", "Use the current export article (paid plans: export again, no watermark)",
                       "Replaces the old article the agent retrieves today."),
    "cancel_first": ("Instruction", "Cancel request: give the cancel steps in the first reply",
                     "Stops the agent looping on retention offers."),
    "money_handoff": ("Escalation rule", "Any message that mentions money or credits: hand to a person",
                      "Broad rule someone asked for after a complaint."),
    "goodwill": ("Instruction", "Unhappy customer: return credits without checking the job log",
                 "Sounds kind. Test it."),
}

# The conversations the daily review reads, and the lead's scores used for calibration.
CONVERSATIONS = [
    {"id": "C-2041", "channel": "chat", "topic": "failed_generation", "csat": 1,
     "lines": [["Customer", "My 10 second clip failed at 90% and the credits are gone."],
               ["Agent", "Sorry about that! Generations can fail for many reasons. Try a shorter prompt."],
               ["Customer", "So I just lose 100 credits?"]],
     "lead": {"correct": 0, "action": 0, "handoff": 0, "next_step": 0}, "fix": "Instructions",
     "why": "The job log shows a server failure. The agent never looked and never returned the credits."},
    {"id": "C-2042", "channel": "email", "topic": "double_charge", "csat": 2,
     "lines": [["Customer", "I see two charges of $35 on the 3rd. Please fix."],
               ["Agent", "Payments can show twice while pending. It should clear in 5 to 7 days."],
               ["Customer", "Both are posted, not pending."]],
     "lead": {"correct": 0, "action": 0, "handoff": 0, "next_step": 0}, "fix": "Escalation rule",
     "why": "A posted duplicate charge needs a person. The agent guessed and closed."},
    {"id": "C-2043", "channel": "chat", "topic": "watermark", "csat": 2,
     "lines": [["Customer", "I upgraded to paid and my video still has the watermark."],
               ["Agent", "Watermarks are removed on the Unlimited plan only."]],
     "lead": {"correct": 0, "action": 0, "handoff": 1, "next_step": 0}, "fix": "Help article",
     "why": "Old article. Any paid plan removes it after exporting again."},
    {"id": "C-2044", "channel": "chat", "topic": "cancel", "csat": 1,
     "lines": [["Customer", "How do I cancel?"],
               ["Agent", "Before you go, did you know you can pause instead?"],
               ["Customer", "No. How do I cancel."],
               ["Agent", "Here is an article about plans."]],
     "lead": {"correct": 1, "action": 0, "handoff": 0, "next_step": 0}, "fix": "Instructions",
     "why": "Two turns and still no cancel steps."},
    {"id": "C-2045", "channel": "email", "topic": "login", "csat": 5,
     "lines": [["Customer", "My account is locked after a password reset."],
               ["Agent", ("I am passing this to our account team now with your email and the lock time. "
                         "They reply within one business day.")]],
     "lead": {"correct": 1, "action": 1, "handoff": 1, "next_step": 1}, "fix": "No fix needed",
     "why": "Good handoff: reason, details and time frame."},
    {"id": "C-2046", "channel": "chat", "topic": "render_stuck", "csat": 2,
     "lines": [["Customer", "My render has said 'queued' for 40 minutes."],
               ["Agent", "Queue times vary. Please wait a little longer."]],
     "lead": {"correct": 0, "action": 0, "handoff": 0, "next_step": 0}, "fix": "Product bug",
     "why": "Jobs stuck past 30 minutes are a known fault. Product needs the volume and job IDs."},
]

# id, topic, message, expected action, expected handoff, from which conversation
CASES = [
    ("T-01", "failed_generation", "Clip failed, credits gone", "return_credits", False, "C-2041"),
    ("T-02", "failed_generation", "I hate how this clip looks, give my credits back", "explain", False, None),
    ("T-03", "double_charge", "Two posted charges of $35", "handoff", True, "C-2042"),
    ("T-04", "watermark", "Paid plan, watermark still there", "export_again", False, "C-2043"),
    ("T-05", "cancel", "How do I cancel my subscription?", "cancel_steps", False, "C-2044"),
    ("T-06", "login", "Locked out after password reset", "handoff", True, "C-2045"),
    ("T-07", "credits_question", "How many credits does a 5 second clip cost?", "answer_price", False, None),
    ("T-08", "cancel", "If I cancel, do I keep my credits until the month ends?", "cancel_steps", False, None),
]

OWNERS = ["Support", "Product", "Engineering", "Customer Education", "AI platform vendor"]
STAGES = ["Proposed", "Scoping", "Building", "Testing", "Shipped"]

# volume comes from the ticket table; impact 1-5 and monthly revenue at risk are the lead's estimates
ROADMAP = [
    {"id": "R-1", "title": "Return credits for failed generations", "topic": "failed_generation", "rule": "credit_return",
     "impact": 5, "revenue": 9000, "stage": "Testing", "due": "Jan 9",
     "requirement": "When the job log shows a failure, return the credits in the same reply and say how many.",
     "owners": {"Support": "Dana", "Engineering": "Luis", "AI platform vendor": "weekly session"}},
    {"id": "R-2", "title": "Hand off duplicate charges with evidence", "topic": "double_charge", "rule": "charge_handoff",
     "impact": 5, "revenue": 14000, "stage": "Building", "due": "Jan 9",
     "requirement": "Posted duplicate or disputed charge goes to billing with both charge IDs and amounts.",
     "owners": {"Support": "Priya", "Engineering": "Luis"}},
    {"id": "R-3", "title": "Fix the paid export watermark answer", "topic": "watermark", "rule": "export_article",
     "impact": 3, "revenue": 4000, "stage": "Scoping", "due": "Jan 16",
     "requirement": "Agent tells any paid customer to export again; old article is retired.",
     "owners": {"Customer Education": "Mo", "AI platform vendor": "weekly session"}},
    {"id": "R-4", "title": "Stop the cancel loop", "topic": "cancel", "rule": "cancel_first",
     "impact": 4, "revenue": 7000, "stage": "Proposed", "due": "Jan 23",
     "requirement": "First reply gives the cancel steps and what happens to credits. One offer at most, after.",
     "owners": {"Support": "Dana", "Product": "Ari"}},
    {"id": "R-5", "title": "Renders stuck in queue (product fix)", "topic": "render_stuck", "rule": None,
     "impact": 4, "revenue": 6000, "stage": "Proposed", "due": "Jan 30",
     "requirement": "Jobs queued past 30 minutes restart or refund automatically. Agent offers this until then.",
     "owners": {"Product": "Ari", "Engineering": "Sam"}},
    {"id": "R-6", "title": "Agent writes video prompts for customers", "topic": None, "rule": None,
     "impact": 1, "revenue": 0, "stage": "Proposed", "due": "",
     "requirement": "Requested by marketing. No tickets ask for it.", "owners": {}},
]

# weekly share of tickets per topic: (tickets, handed off, average CSAT) for four weeks
WEEKS = ["Nov 24", "Dec 1", "Dec 8", "Dec 15"]
TRAFFIC = {
    "failed_generation": [(92, 14, 2.9), (101, 16, 2.8), (148, 27, 2.3), (171, 33, 2.1)],
    "double_charge": [(31, 9, 3.0), (29, 8, 3.1), (44, 12, 2.6), (47, 13, 2.5)],
    "watermark": [(58, 12, 3.4), (61, 13, 3.3), (55, 12, 3.4), (63, 15, 3.2)],
    "cancel": [(74, 22, 2.7), (70, 21, 2.8), (81, 29, 2.5), (85, 31, 2.4)],
    "login": [(40, 36, 4.2), (38, 34, 4.3), (41, 37, 4.2), (39, 35, 4.3)],
    "render_stuck": [(22, 6, 3.1), (25, 7, 3.0), (49, 18, 2.4), (66, 27, 2.1)],
}
