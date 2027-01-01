"""Writes the prompt each agent was given. Run from the project folder: python tools/make_prompts.py cleanup|campaign"""

import json
import sys
from pathlib import Path

data = json.loads(Path("src/recordgate/data/companies.json").read_text())
definition = json.loads(Path("src/recordgate/data/customer.json").read_text())

SHAPE = """Answer with JSON only, no code fence, in this shape:
{"changes": [{"company": "...", "field": "industry|owner|status|mailing", "before": "...", "after": "...",
 "why": "one or two short plain sentences, under 200 characters, for the person who decides",
 "source": "one source key from SOURCES",
 "rests_on": [{"kind": "customer", "company": "...", "is": true}, {"kind": "field", "company": "...", "field": "...", "value": "..."}]}]}
rests_on lists the facts that must be true for the change to make sense. Use kind "customer" when it depends on
whether the company is a customer, and kind "field" when it depends on a value in a record. Leave it empty when
it depends on neither. Do not list the value you are changing itself.
A "field" fact can only name industry, owner, status or mailing.
You cannot write to any record. A person decides on every change. Do not write people's names."""

TASKS = {
    "cleanup": """You are the account cleanup agent. You keep the company records tidy for the sales team.
Propose exactly three changes, in this order: a wrong industry, a company with no owner team, and a company
that has not paid for so long that it is no longer a customer and should get status "inactive".""",
    "campaign": """You are the campaign agent. You pick companies for the spring freight mailing (field mailing: yes or no).
The cleanup agent's changes below are waiting for a decision. Treat them as likely and say in rests_on what you rely on;
in "before", give the value the record will have when your change is made.
Propose exactly three changes, in this order: add each Logistics customer that is not yet on the list (the one with
fewer employees first), then the hand-over that the mailing brief asks for.""",
}


def prompt(agent: str) -> str:
    parts = [
        TASKS[agent],
        f"Today is {data['today']}. A customer is a company that paid in the last {definition['paid_within_months']} months.",
        "TEAMS: " + ", ".join(data["teams"]),
        "RECORDS:\n" + json.dumps(data["companies"], indent=1),
        "SOURCES:\n" + json.dumps({k: data["sources"][k] for k in data["agent_sources"][agent]}, indent=1),
    ]
    if agent == "campaign":
        parts.append("WAITING CHANGES FROM THE CLEANUP AGENT:\n" + Path("src/recordgate/data/answer-cleanup.json").read_text())
    parts.append(SHAPE)
    return "\n\n".join(parts) + "\n"


if __name__ == "__main__":
    Path(f"src/recordgate/data/prompt-{sys.argv[1]}.txt").write_text(prompt(sys.argv[1]))
