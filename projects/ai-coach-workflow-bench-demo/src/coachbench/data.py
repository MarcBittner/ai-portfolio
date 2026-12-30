"""Made-up teams and their weekly work."""

TEAMS = {
    "sales": {
        "name": "Sales operations",
        "goal": "Send the Monday pipeline review to regional leads",
        "steps": [
            "Export open deals from the CRM",
            "Summarize what changed in each large deal since last week",
            "Flag deals with no next step and draft a note to each owner",
            "Decide which deals to drop from the forecast",
            "Send the review to regional leads",
        ],
    },
    "hr": {
        "name": "People team",
        "goal": "Answer employee questions about leave",
        "steps": [
            "Read the incoming question",
            "Find the matching section of the leave policy",
            "Draft a reply that quotes the policy",
            "Check the employee's salary band and leave balance",
            "Approve any exception to the policy",
        ],
    },
    "finance": {
        "name": "Finance",
        "goal": "Explain monthly budget differences",
        "steps": [
            "Pull actuals and budget into one sheet",
            "Calculate the difference for each cost line",
            "Draft a plain explanation of the five largest differences",
            "Ask budget owners to confirm the reasons",
            "Sign off the report",
        ],
    },
}

TOOLS = {
    "copilot": {"name": "Microsoft Copilot", "where": "the instructions of a Copilot agent",
                "files": "add the documents as the agent's knowledge sources"},
    "chatgpt": {"name": "ChatGPT", "where": "the instructions of a custom GPT or a project",
                "files": "upload the documents to the GPT or project"},
    "claude": {"name": "Claude", "where": "the instructions of a Claude project",
               "files": "add the documents to the project knowledge"},
    "gemini": {"name": "Gemini", "where": "the instructions of a Gem",
               "files": "attach the documents to the Gem"},
}
