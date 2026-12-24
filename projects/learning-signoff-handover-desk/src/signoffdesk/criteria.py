"""The quality standard: what a second reader looks for, and at which stage."""
from dataclasses import dataclass

STAGES = ["analysis", "design", "development", "evaluation"]
STAGE_NAMES = {"analysis": "Performance analysis", "design": "Design", "development": "Development",
               "evaluation": "Evaluation"}
READ_MINUTES = {"analysis": 40, "design": 45, "development": 30, "evaluation": 30}


@dataclass(frozen=True)
class Criterion:
    name: str
    looks_for: str
    ask: str
    stages: tuple[str, ...]
    critical: bool


ALL = tuple(STAGES)
CRITERIA = {
    "gap": Criterion(
        "Gap without evidence", "The performance gap has a figure and names the source it came from.",
        "Which number would tell us this gap has closed, and who measured it?", ("analysis", "design"), True),
    "cause": Criterion(
        "Cause training cannot fix", "The root cause is missing knowledge or skill, not pay, time, tools or policy.",
        "If people were paid double to do this right tomorrow, could they? If yes, why are we building a course?",
        ("analysis",), True),
    "source": Criterion(
        "Source that does not exist", "Every source cited in the text is in the source list.",
        "Open each source the draft cites. Which one can you not open?", ALL, True),
    "confidential": Criterion(
        "Confidential data in the draft", "No email address, phone number or employee number is left in the text.",
        "What in this draft would you not read aloud in the canteen?", ALL, True),
    "tested": Criterion(
        "Objective nobody tests", "Every objective has at least one assessment item linked to it.",
        "Cover the assessment. Which objective could a learner fail without us noticing?",
        ("design", "evaluation"), True),
    "level": Criterion(
        "Test does not match the objective", "An objective about doing is tested by doing, not only by recall.",
        "Could someone pass this item and still get it wrong on the job?",
        ("design", "development", "evaluation"), True),
    "practice": Criterion(
        "Objective without practice", "Every objective is practised before it is tested.",
        "Where does the learner try this and get feedback before it counts?", ("design", "development"), False),
    "verb": Criterion(
        "Objective that cannot be observed", "Objectives start with something you can see a person do.",
        "What would I see on camera if the learner had met this objective?", ("design",), False),
    "transfer": Criterion(
        "No measure on the job", "Success is measured in behaviour at work, not only satisfaction or completion.",
        "What will be different in week six, and who will look?", ("design", "evaluation"), False),
    "check": Criterion(
        "AI use or human check not recorded", "The piece says where AI was used and which role checked it.",
        "Who stands behind the parts the model wrote?", ALL, False),
}
