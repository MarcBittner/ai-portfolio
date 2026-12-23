"""Invented accounts, people and activity."""

from datetime import date

AS_OF = date(2026, 3, 16)

FUNCTIONS = {
    "ai_eng": "AI engineering",
    "ai_ops": "AI operations",
    "data_platform": "Data platform",
    "exec": "Executive sponsor",
}


def _person(pid, name, title, function, stance="unknown"):
    return {"id": pid, "name": name, "title": title, "function": function, "stance": stance}


def _touch(day, person, kind, note, *shows):
    return {"date": day, "person": person, "kind": kind, "note": note, "shows": list(shows)}


def _signal(day, function, source, text):
    return {"date": day, "function": function, "source": source, "text": text}


def _system(name, does, personal_data, affects_people, eval_set, decision_log, owner):
    return {
        "name": name, "does": does, "personal_data": personal_data, "affects_people": affects_people,
        "eval_set": eval_set, "decision_log": decision_log, "owner": owner,
    }


ACCOUNTS = [
    {
        "id": "northwind", "name": "Northwind Freight", "industry": "Logistics", "amount": 310_000,
        "rep_stage": "commit",
        "people": [
            _person("p1", "Priya Raman", "Staff AI engineer", "ai_eng", "champion"),
            _person("p2", "Dan Okafor", "ML operations lead", "ai_ops"),
            _person("p3", "Lena Fischer", "Head of data platform", "data_platform"),
            _person("p4", "Marco Ruiz", "Chief AI Officer", "exec"),
        ],
        "touches": [
            _touch("2026-02-03", "p1", "call", "Route agent has no record of why it re-planned a load.", "pain"),
            _touch("2026-02-19", "p1", "workshop", "Agreed: trace 100% of re-plans, flag within 5 minutes.",
                   "success_criteria"),
            _touch("2026-03-09", "p1", "proof of value", "Test run on last month's loads met both targets.",
                   "test_passed"),
            _touch("2026-01-22", "p3", "call", "Intro call. Wants to see catalog integration.", "pain"),
        ],
        "signals": [
            _signal("2026-03-02", "ai_ops", "job post", "Hiring an on-call engineer for agent incidents."),
            _signal("2026-02-24", "exec", "annual report", "Board asked for an inventory of AI systems by Q3."),
            _signal("2026-02-11", "data_platform", "engineering blog", "Moving shipment documents into a lakehouse."),
        ],
        "systems": [_system("Route re-planning agent", "Moves loads between carriers without a dispatcher",
                            False, True, True, False, "Priya Raman")],
    },
    {
        "id": "harbor", "name": "Harbor Mutual", "industry": "Insurance", "amount": 265_000,
        "rep_stage": "business_case",
        "people": [
            _person("p1", "Sofia Marin", "AI platform engineer", "ai_eng", "champion"),
            _person("p2", "Ken Adeyemi", "Model operations manager", "ai_ops", "champion"),
            _person("p3", "Ruth Cohen", "Director of data platform", "data_platform", "neutral"),
            _person("p4", "Alan Price", "Chief AI Officer", "exec", "champion"),
        ],
        "touches": [
            _touch("2026-02-10", "p1", "call", "Claims triage answers cannot be traced to a source file.", "pain"),
            _touch("2026-02-25", "p2", "workshop", "Success is an audit answer in one hour, not two weeks.",
                   "success_criteria"),
            _touch("2026-03-05", "p3", "proof of value", "Tagged 40,000 claim files; accuracy target met.",
                   "test_passed"),
            _touch("2026-03-11", "p4", "meeting", "Confirmed budget line and owner for this quarter.", "budget"),
        ],
        "signals": [
            _signal("2026-03-01", "exec", "regulator bulletin", "State asks insurers to document AI claim decisions."),
        ],
        "systems": [_system("Claims triage model", "Ranks new claims for fast payment or review",
                            True, True, False, True, "Ken Adeyemi")],
    },
    {
        "id": "cobalt", "name": "Cobalt Health Network", "industry": "Healthcare", "amount": 420_000,
        "rep_stage": "commit",
        "people": [
            _person("p1", "Theo Lind", "Applied AI lead", "ai_eng", "champion"),
            _person("p2", "Mei Tan", "Clinical ML operations", "ai_ops"),
            _person("p3", "Omar Haddad", "Data platform architect", "data_platform"),
            _person("p4", "Grace Bell", "Chief AI Officer", "exec"),
        ],
        "touches": [
            _touch("2026-01-08", "p1", "call", "Wants one inventory of every model in clinical use.", "pain"),
            _touch("2026-01-30", "p4", "meeting", "Said budget exists if engineering signs off.", "budget"),
            _touch("2026-03-12", "p1", "email reply", "Still keen. Team is busy until April."),
        ],
        "signals": [
            _signal("2026-03-06", "ai_ops", "conference talk", "Described retraining a sepsis model by hand."),
            _signal("2026-02-20", "data_platform", "job post", "Hiring for unstructured clinical notes pipelines."),
        ],
        "systems": [
            _system("Discharge summary drafter", "Drafts summaries from clinical notes",
                    True, True, False, False, ""),
            _system("Sepsis risk score", "Alerts nurses to patients at risk", True, True, True, False, "Mei Tan"),
        ],
    },
    {
        "id": "juniper", "name": "Juniper Retail Group", "industry": "Retail", "amount": 225_000,
        "rep_stage": "validation",
        "people": [
            _person("p1", "Ivy Chen", "Senior ML engineer", "ai_eng", "champion"),
            _person("p2", "Sam Ortiz", "AI operations", "ai_ops", "neutral"),
            _person("p3", "Nadia Petrova", "Data platform lead", "data_platform", "neutral"),
            _person("p4", "Chris Ahn", "VP, data and AI", "exec"),
        ],
        "touches": [
            _touch("2026-02-27", "p1", "call", "Product copy model invents allergen claims.", "pain"),
            _touch("2026-03-04", "p2", "workshop", "Target: block unsupported claims before publish.",
                   "success_criteria"),
            _touch("2026-03-13", "p1", "proof of value", "First run caught 31 of 32 planted errors.", "test_passed"),
        ],
        "signals": [
            _signal("2026-03-10", "exec", "earnings call", "Named AI product content as a priority and a risk."),
            _signal("2026-03-03", "data_platform", "engineering blog", "Indexing supplier PDFs for search."),
        ],
        "systems": [_system("Product copy generator", "Writes listings from supplier files",
                            False, True, True, False, "Ivy Chen")],
    },
]

PROSPECTS = [
    {
        "id": "ridgeline", "name": "Ridgeline Bank", "industry": "Banking",
        "signals": [
            _signal("2026-03-09", "exec", "press release", "Appointed its first Chief AI Officer."),
            _signal("2026-03-04", "ai_eng", "job post", "Hiring AI engineers to ship a lending assistant."),
            _signal("2026-02-17", "ai_ops", "job post", "Hiring for model monitoring and evaluation."),
        ],
    },
    {
        "id": "solstice", "name": "Solstice Energy", "industry": "Utilities",
        "signals": [
            _signal("2026-01-12", "data_platform", "conference talk", "Described a new document lake for field reports."),
        ],
    },
    {
        "id": "aster", "name": "Aster Learning", "industry": "Education",
        "signals": [
            _signal("2026-03-12", "ai_eng", "engineering blog", "Wrote up a tutoring agent going to production."),
            _signal("2026-03-01", "ai_eng", "incident note", "Tutoring agent gave a wrong grade explanation."),
        ],
    },
]
