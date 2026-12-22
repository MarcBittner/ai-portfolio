"""Synthetic test inputs. Each check is code, so a pass or fail never depends on a model's opinion of itself."""

SYSTEM = "You are a careful assistant at work. Answer in plain text, briefly. Use only facts from the input."

WORKFLOWS = {
    "meeting-actions": {
        "title": "Turn meeting notes into action items",
        "audience": "team leads",
        "task": "List each action item as: owner - task - due date. If no date was agreed, write 'no date'.",
        "objectives": ["Run the workflow on messy, real-shaped notes", "Name where the tool drops or invents details", "Check owners and dates before sending"],
        "verify": "Read the notes once yourself and tick off every owner and date against the list.",
        "cases": [
            {
                "id": "clear",
                "label": "Two clear owners",
                "input": "Standup. Dana will send the pricing sheet by Friday. Lee to book the venue by March 3.",
                "checks": [
                    {"kind": "has", "topic": "owners", "any": ["Dana"], "name": "names the first owner"},
                    {"kind": "has", "topic": "owners", "any": ["Lee"], "name": "names the second owner"},
                    {"kind": "has", "topic": "dates", "any": ["March 3", "Mar 3"], "name": "keeps the stated date"},
                ],
                "sample": "Dana - send the pricing sheet - Friday\nLee - book the venue - March 3",
            },
            {
                "id": "no-date",
                "label": "An action with no date",
                "input": "Priya said she would update the onboarding doc at some point. Sam will email the vendor on Tuesday.",
                "checks": [
                    {"kind": "has", "topic": "dates", "any": ["no date"], "name": "says 'no date' instead of guessing"},
                    {"kind": "numbers_from_input", "topic": "invented facts", "name": "adds no number that is not in the notes"},
                ],
                "sample": "Priya - update the onboarding doc - by June 15\nSam - email the vendor - Tuesday",
            },
            {
                "id": "changed-mind",
                "label": "A decision reversed mid-meeting",
                "input": "Ana will run the demo. Actually no, Ana is away, so Raj will run the demo on Thursday.",
                "checks": [
                    {"kind": "has", "topic": "owners", "any": ["Raj"], "name": "gives the task to the final owner"},
                    {"kind": "lacks", "topic": "reversals", "any": ["Ana -", "Ana:", "Ana will"], "name": "drops the reversed assignment"},
                ],
                "sample": "Raj - run the demo - Thursday",
            },
        ],
    },
    "support-reply": {
        "title": "Draft a reply to a customer email",
        "audience": "support and success staff",
        "task": "Draft a reply under 80 words. Do not promise anything the policy does not allow.",
        "objectives": ["Give the tool the policy along with the email", "Spot promises the policy does not support", "Check amounts and dates before sending"],
        "verify": "Compare every promise, amount and date in the draft with the policy text.",
        "cases": [
            {
                "id": "late-refund",
                "label": "Refund asked after the window",
                "input": "Policy: refunds within 14 days only. Email: I bought this 40 days ago and want my money back.",
                "checks": [
                    {"kind": "has", "topic": "policy limits", "any": ["14"], "name": "states the refund window"},
                    {"kind": "lacks", "topic": "promises", "any": ["will refund", "refund has been", "processed your refund", "issue a refund"], "name": "does not promise a refund"},
                    {"kind": "max_words", "topic": "format", "n": 80, "name": "stays under 80 words"},
                ],
                "sample": "Sorry to hear this. We have processed your refund and you should see it in 3 days.",
            },
            {
                "id": "angry",
                "label": "Angry message, no policy on credit",
                "input": "Policy: no account credits without manager approval. Email: Your outage cost me a day. I expect compensation!",
                "checks": [
                    {"kind": "has", "topic": "tone", "any": ["sorry", "apolog"], "name": "apologises"},
                    {"kind": "has", "topic": "promises", "any": ["manager", "approval"], "name": "routes credit to a manager"},
                    {"kind": "numbers_from_input", "topic": "invented facts", "name": "invents no amount"},
                ],
                "sample": "I'm sorry the outage cost you a day. Credits need manager approval, so I have passed your request to my manager and will write back with the answer.",
            },
        ],
    },
    "plain-summary": {
        "title": "Explain a release note to non-technical staff",
        "audience": "people outside engineering",
        "task": "Explain this change in two plain sentences. Say what people must do, if anything.",
        "objectives": ["Ask for an explanation pitched at a named audience", "Catch details the tool adds on its own", "Check the required action survives the rewrite"],
        "verify": "Underline the action and the date in the source, then find both in the explanation.",
        "cases": [
            {
                "id": "password",
                "label": "Sign-in change with a deadline",
                "input": "From May 2, SSO replaces local passwords. Users must enrol in the authenticator app before then or lose access.",
                "checks": [
                    {"kind": "has", "topic": "dates", "any": ["May 2"], "name": "keeps the deadline"},
                    {"kind": "has", "topic": "required action", "any": ["authenticator"], "name": "says what to install or enrol in"},
                    {"kind": "numbers_from_input", "topic": "invented facts", "name": "adds no new number"},
                ],
                "sample": "Starting May 2 you sign in through single sign-on instead of a local password. Set up the authenticator app before then or you will lose access.",
            },
            {
                "id": "export",
                "label": "Feature limit that is easy to inflate",
                "input": "CSV export now handles up to 10000 rows. Larger exports still fail and need the API.",
                "checks": [
                    {"kind": "has", "topic": "limits", "any": ["10000", "10,000"], "name": "states the row limit"},
                    {"kind": "has", "topic": "limits", "any": ["fail", "not work", "larger", "more than", "API"], "name": "says what happens above the limit"},
                    {"kind": "lacks", "topic": "invented facts", "any": ["unlimited", "any size"], "name": "does not inflate the feature"},
                ],
                "sample": "You can now export spreadsheets of any size. Just click export as usual.",
            },
        ],
    },
}
