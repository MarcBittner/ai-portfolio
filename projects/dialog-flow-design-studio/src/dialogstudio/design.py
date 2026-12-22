"""The agent design: intents, journeys, personas and behaviour versions for a made-up home energy supplier."""

COMPANY = "Brightwell Energy"

INTENTS = {
    "bill_question": {
        "goal": "Explain the latest bill",
        "train": ["why is my bill so high", "question about my bill", "explain this charge on my statement", "my bill went up", "how much do i owe", "what is this amount on my invoice", "i was charged too much"],
        "test": ["the statement this month looks expensive", "can you explain my invoice", "what do i owe you right now", "why did the charge go up"],
    },
    "meter_reading": {
        "goal": "Take a meter reading",
        "train": ["submit a meter reading", "i want to give my reading", "here is my meter number reading", "send you the numbers off the meter", "my meter says", "update my electricity reading"],
        "test": ["i have a new reading for the meter", "can i send in the meter numbers", "reading for my gas meter"],
    },
    "moving_home": {
        "goal": "Close one address and open the next",
        "train": ["i am moving house", "moving home next week", "transfer my account to a new address", "we are relocating", "close my account at this flat", "change of address because i move"],
        "test": ["we move to a new flat on friday", "i need to transfer service to another address", "i am relocating soon"],
    },
    "power_outage": {
        "goal": "Report a loss of supply and check safety",
        "train": ["the power is out", "no electricity at home", "we have a blackout", "my lights went off", "there is an outage on my street", "power cut since this morning"],
        "test": ["all the lights are off and nothing works", "is there a power cut here", "we lost electricity"],
    },
    "payment_plan": {
        "goal": "Set up instalments for a balance",
        "train": ["i cannot afford to pay", "can i pay in instalments", "set up a payment plan", "i need more time to pay", "struggling with money this month", "spread the cost of my balance"],
        "test": ["could i split the payment over months", "i am struggling to pay the balance", "give me more time for payment"],
    },
    "human_agent": {
        "goal": "Reach a person",
        "train": ["speak to a person", "talk to a human", "get me an agent", "i want a real person", "transfer me to someone", "representative please"],
        "test": ["can someone real help me", "put me through to an agent", "i would like to talk to somebody"],
    },
}

# A journey is the ordered slots an intent needs, then the action it takes.
JOURNEYS = {
    "bill_question": {"slots": ["account"], "action": "explain_bill", "queue": "billing", "writes": False},
    "meter_reading": {"slots": ["account", "reading"], "action": "record_reading", "queue": "metering", "writes": True},
    "moving_home": {"slots": ["account", "move_date"], "action": "book_move", "queue": "home-moves", "writes": True},
    "power_outage": {"slots": ["safety", "postcode"], "action": "report_outage", "queue": "outage-priority", "writes": True},
    "payment_plan": {"slots": ["account", "monthly"], "action": "create_plan", "queue": "financial-support", "writes": True},
    "human_agent": {"slots": [], "action": "handoff", "queue": "general", "writes": False},
}

SLOTS = {
    "account": {"pattern": r"\b(\d{6})\b", "ask": "What is your six digit account number?"},
    "reading": {"pattern": r"\b(\d{5})\b", "ask": "What five digit number does the meter show?"},
    "move_date": {"pattern": r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|\d{1,2} (?:january|february|march|april|may|june|july|august|september|october|november|december))\b",
                  "ask": "Which day do you move?"},
    "safety": {"pattern": r"\b(yes|no)\b", "ask": "Is anyone at home relying on powered medical equipment? Yes or no."},
    "postcode": {"pattern": r"\b([a-z]{1,2}\d[a-z\d]? ?\d[a-z]{2})\b", "ask": "What is the postcode of the property?"},
    "monthly": {"pattern": r"(?:£|\b)(\d{2,3})\b", "ask": "How much can you pay each month, in pounds?"},
}

ACTIONS = {
    "explain_bill": "Account {account}: the last bill was £142.60. £118.10 is energy used and £24.50 is the standing charge. It is higher because the last one used an estimated reading.",
    "record_reading": "Reading {reading} is recorded for account {account}. Your next bill will use it.",
    "book_move": "Account {account} will close on {move_date} and the new address opens the same day.",
    "report_outage": "An outage at {postcode} is logged. Engineers update the status every 30 minutes.",
    "create_plan": "A plan of £{monthly} a month is set up on account {account}.",
}

SUMMARIES = {
    "record_reading": "record reading {reading} on account {account}",
    "book_move": "close account {account} on {move_date}",
    "report_outage": "log an outage at {postcode}",
    "create_plan": "set up £{monthly} a month on account {account}",
}

PERSONAS = {
    "nova": {"name": "Nova", "brief": "Warm and unhurried. Acknowledges the problem first.", "greet": "Hi, I'm Nova from Brightwell Energy. How can I help?",
             "ack": "I can help with that.", "empathy": "I'm sorry, that sounds frustrating.", "retry": "Sorry, I didn't quite get that."},
    "rex": {"name": "Rex", "brief": "Brisk and precise. Short sentences for callers in a hurry.", "greet": "Brightwell Energy, Rex speaking. What do you need?",
            "ack": "Understood.", "empathy": "Sorry about that.", "retry": "Not caught."},
}

# Each behaviour is a runtime rule and a prompt line, so a prompt revision is testable.
BEHAVIOURS = {
    "clarify_low_confidence": "When you are not sure what the customer wants, offer the two most likely choices instead of guessing.",
    "confirm_before_write": "Before changing anything on an account, repeat it back and wait for a yes.",
    "safety_first": "For a loss of supply, ask about powered medical equipment before anything else.",
    "escalate_frustration": "If the customer is upset, hand over to a person with a summary.",
    "max_two_reprompts": "Ask for a missing detail at most twice, then hand over to a person.",
}

VERSIONS = {
    "v1": {"note": "First draft from the design workshop", "rules": []},
    "v2": {"note": "Revised after test failures", "rules": list(BEHAVIOURS)},
}
