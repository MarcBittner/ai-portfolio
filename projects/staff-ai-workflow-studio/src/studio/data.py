"""Made-up teams and workflows at a made-up national organization with many campus sites."""

# data classes: public, internal, personal, donor, sensitive (pastoral, health, conduct)
# judgment: the step decides something about a person, or is the relationship itself


def _s(id, name, minutes, data="internal", judgment=False, kind="draft"):
    return {"id": id, "name": name, "minutes": minutes, "data": data, "judgment": judgment, "kind": kind}


WORKFLOWS = [
    {
        "id": "coffee-follow-up", "team": "Student Engagement", "name": "Follow up after student coffee chats", "runs": 120, "lead": "Engagement associate",
        "why": "Notes sit in personal documents and follow-ups slip past a week.",
        "steps": [
            _s("talk", "Have the conversation", 45, "personal", True, "human"),
            _s("notes", "Turn rough notes into a clean record", 12, "personal", False, "summarise"),
            _s("flag", "Decide whether a student needs more support", 5, "sensitive", True, "decide"),
            _s("message", "Draft the follow-up message", 10, "personal"),
            _s("crm", "Log interests and next step in Salesforce", 6, "personal", False, "enter"),
        ],
    },
    {
        "id": "grant-report", "team": "Development", "name": "Write a funder progress report", "runs": 6, "lead": "Grants manager",
        "why": "Each report takes days of copying figures out of spreadsheets and old reports.",
        "steps": [
            _s("gather", "Gather program figures", 180, "internal", False, "enter"),
            _s("gifts", "Pull the gift history for this funder", 30, "donor", False, "enter"),
            _s("narrative", "Draft the narrative in the organization's voice", 240, "internal"),
            _s("claims", "Check every figure and claim against the source", 90, "internal", True, "decide"),
            _s("send", "Approve and send to the funder", 20, "donor", True, "human"),
        ],
    },
    {
        "id": "survey-themes", "team": "Research and Evaluation", "name": "Find themes in the campus survey", "runs": 4, "lead": "Evaluation analyst",
        "why": "Thousands of open answers are read by one person, so site leaders get results a term late.",
        "steps": [
            _s("strip", "Remove names from open answers", 120, "personal", False, "enter"),
            _s("code", "Group answers into themes", 600, "internal", False, "summarise"),
            _s("check", "Read a sample against the themes for missed voices", 120, "internal", True, "decide"),
            _s("brief", "Draft a one page brief for each campus", 180, "internal"),
        ],
    },
    {
        "id": "policy-questions", "team": "Operations", "name": "Answer staff policy questions", "runs": 200, "lead": "Operations coordinator",
        "why": "The same travel and expense questions arrive in Slack every week.",
        "steps": [
            _s("find", "Find the policy that applies", 6, "internal", False, "summarise"),
            _s("answer", "Draft an answer that names the policy", 5, "internal"),
            _s("exception", "Decide an exception", 10, "personal", True, "decide"),
        ],
    },
]

PRINCIPLES = [
    {"id": "privacy", "name": "Data privacy and quality", "ask": "What is the most private thing in the input, and is this tool approved for it?"},
    {"id": "accuracy", "name": "Bias and accuracy", "ask": "Who checks the output, and whose voice could it flatten or miss?"},
    {"id": "transparency", "name": "Transparency", "ask": "Would the person reading this be surprised to learn AI drafted it?"},
    {"id": "footprint", "name": "Environmental footprint", "ask": "Is AI needed here, and would a template or a smaller model do?"},
]

SAMPLE_NOTES = (
    "Coffee with Noa Levin (noa.levin@example.edu, 555-014-2290), second year. Loved the Friday dinner, wants to help run the next one. "
    "Studying public health. Asked about the spring service trip and the cost."
)

CONCERNS = [
    "If AI writes my follow-ups, students will feel like a ticket number.",
    "I do not trust it with what students tell me in confidence.",
    "Is this a first step to cutting our jobs?",
    "These tools use a lot of energy and water. That is against our values.",
]
