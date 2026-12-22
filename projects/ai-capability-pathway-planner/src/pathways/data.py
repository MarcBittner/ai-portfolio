"""Invented employers, capability catalog and learning portfolio."""

POPULATIONS = {"frontline": "Frontline staff", "knowledge": "Knowledge workers",
               "leaders": "People leaders", "technical": "Technical specialists"}
LEVELS = {1: "Aware", 2: "Practitioner", 3: "Advanced"}
TIERS = ["Foundational", "Applied", "Specialized"]

# id: (name, tier, rivals offering it out of 5, commercial value 1-5, success measure, keywords)
CAPABILITIES = {
    "ai_basics": ("Everyday AI assistant use", "Foundational", 5, 3,
                  "80% complete a real work task with an assistant and pass a task check",
                  r"assistant|copilot|chat tool|summar|draft"),
    "responsible_use": ("Privacy and responsible use", "Foundational", 3, 4,
                        "No restricted data in sampled prompts; 90% pass a scenario check",
                        r"privacy|patient data|policy holder|confidential|sensitive|responsible|allowed"),
    "output_checking": ("Checking AI output", "Foundational", 2, 4,
                        "Learners catch 8 of 10 seeded errors in a work sample",
                        r"check|verify|wrong|mistake|made[- ]up|accura|trust"),
    "workflow_redesign": ("Redesigning a workflow around AI", "Applied", 2, 5,
                          "Each cohort ships one redesigned workflow with a measured time saving",
                          r"workflow|process|handoff|backlog|redesign|rework|turnaround"),
    "agent_supervision": ("Supervising AI agents", "Applied", 1, 5,
                          "Learners set review limits for one agent task and handle a seeded failure",
                          r"agent|automat|escalat|overnight"),
    "use_case_choice": ("Choosing and funding AI use cases", "Applied", 2, 4,
                        "Leaders rank three use cases with cost, risk and owner",
                        r"use case|invest|fund|prioriti|roadmap|which projects|budget|decide which"),
    "evaluation": ("Building and evaluating AI systems", "Specialized", 1, 4,
                   "Learners ship an evaluation set that fails on a seeded regression",
                   r"evaluat|model|pipeline|retrieval|build|monitor|drift"),
}

# (capability, populations, level, title, enrolled, completed %, assessment gain, used on the job %, client rating)
PORTFOLIO = [
    ("ai_basics", ["frontline", "knowledge", "leaders"], 1, "AI at Work essentials", 1240, 86, 21, 58, 4.4),
    ("responsible_use", ["knowledge", "leaders"], 1, "Responsible AI in practice", 610, 91, 14, 24, 4.1),
    ("output_checking", ["knowledge"], 2, "Trust but verify: reviewing AI work", 215, 72, 19, 49, 4.5),
    ("workflow_redesign", ["leaders"], 2, "Leading AI-enabled teams", 180, 64, 11, 31, 3.9),
    ("use_case_choice", ["leaders"], 1, "AI strategy for managers", 95, 48, 6, 17, 3.4),
    ("evaluation", ["technical"], 3, "Applied machine learning certificate", 130, 55, 24, 52, 4.2),
    ("ai_basics", ["knowledge"], 1, "Spreadsheet-to-AI primer", 40, 37, 4, 11, 3.1),
]

EMPLOYERS = {
    "brightwater": ("Brightwater Health", "Regional health system, 9,000 staff", [
        "Nurses and schedulers want an assistant that can summarize shift notes.",
        "Compliance says staff must know which patient data is never allowed in a chat tool.",
        "Coders in billing must check AI suggested codes because wrong codes get claims denied.",
        "Department managers want to redesign the discharge process to cut turnaround time.",
        "Directors need help choosing which projects to fund next year.",
        "The data team will build and monitor a model that predicts missed appointments.",
    ]),
    "cedarline": ("Cedarline Insurance", "Property insurer, 2,400 staff", [
        "Claims adjusters draft letters by hand and want a writing assistant.",
        "Adjusters must verify AI summaries of claim files before they act on them.",
        "Operations wants agents to triage new claims overnight and escalate the hard ones.",
        "Team leads must supervise those agents and know when to stop them.",
        "Staff are unsure what policy holder data is sensitive under company rules.",
        "Executives want a roadmap for which AI use cases to invest in first.",
    ]),
    "northfield": ("Northfield Manufacturing", "Industrial parts maker, 5,600 staff", [
        "Line technicians want to ask an assistant about repair steps.",
        "Technicians must not trust a wrong torque value without checking the manual.",
        "Planners have a purchasing backlog and want to redesign the approval process.",
        "Engineers want to build a retrieval pipeline over maintenance records and evaluate it.",
        "Plant managers need to decide which automation gets budget.",
    ]),
}
