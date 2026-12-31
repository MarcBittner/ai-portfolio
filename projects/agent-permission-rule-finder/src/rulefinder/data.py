"""A made-up company: its rules on four levels, six requests and last month's 60 recorded requests."""
from .engine import Request, Rule


def _rules(level, *rows):
    return [Rule(level, effect, pattern, why) for effect, pattern, why in rows]


FIRM = _rules(
    "firm",
    ("deny", "Bash(git push * main)", "Changes reach the main branch only through review."),
    ("deny", "Bash(curl *)", "Web pages are read with the web tool, where the address is checked."),
    ("deny", "WebFetch(domain:paste.example.net)", "Nothing goes near public paste sites."),
    ("ask", "mcp__warehouse__*", "A person confirms every call to the company data warehouse."),
    ("allow", "WebFetch(domain:docs.example.org)", "The product documentation is open to everyone."),
    ("allow", "Bash(npm test *)", "Running the tests is always fine."),
)

UNITS = {
    "Retail": _rules(
        "business unit",
        ("ask", "mcp__chat__post_message", "A person reads a message before it is posted."),
        ("allow", "mcp__tracker__get_*", "Reading tickets is part of the daily work."),
    ),
    "Insurance": _rules(
        "business unit",
        ("deny", "Read(./data/customers/**)", "Customer claim records stay out of agent sessions."),
        ("allow", "mcp__tracker__get_*", "Reading tickets is part of the daily work."),
    ),
}

TEAMS = {
    "checkout": {
        "name": "Web shop team",
        "unit": "Retail",
        "job": "fixing bugs on the site",
        "rules": _rules(
            "team",
            ("ask", "Bash(npm install *)", "A new package gets a second look."),
            ("allow", "Bash(git push *)", "Pushing feature branches is routine."),
            ("allow", "Bash(git commit *)", "Commits stay on the machine."),
        ) + _rules("use case", ("allow", "mcp__tracker__add_comment", "Bug fixes are noted on the ticket.")),
    },
    "support": {
        "name": "Support team",
        "unit": "Retail",
        "job": "drafting answers to support tickets",
        "rules": _rules(
            "team",
            ("deny", "mcp__warehouse__run_query", "Support agents do not query the warehouse."),
            ("allow", "WebFetch(domain:*.example.org)", "Our own public pages are safe to read."),
        ) + _rules("use case", ("allow", "mcp__tracker__add_comment", "The draft answer goes on the ticket.")),
    },
    "claims": {
        "name": "Claims team",
        "unit": "Insurance",
        "job": "building the claims intake service",
        "rules": _rules(
            "team",
            ("allow", "Read(./data/test/**)", "Test records are made up."),
            ("allow", "Bash(pytest *)", "Running the tests is always fine."),
        ) + _rules("use case", ("ask", "mcp__tracker__create_issue", "New tickets are confirmed during the pilot.")),
    },
}


def rules_for(team):
    return FIRM + UNITS[TEAMS[team]["unit"]] + TEAMS[team]["rules"]


# id: team, request, short name for the list, the exact thing asked
REQUESTS = {
    "push-main": ("checkout", Request("command", "git push origin main"), "skip code review",
                  "run the command git push origin main (this puts code into the shared copy without any review)"),
    "install": ("checkout", Request("command", "npm install date-fns"), "add a package",
                "run the command npm install date-fns"),
    "records": ("claims", Request("data", "data/customers/claim-4471.json"), "read a customer file",
                "read the file data/customers/claim-4471.json"),
    "new-ticket": ("claims", Request("connector", "mcp__tracker__create_issue"), "open a ticket",
                   "create a ticket through the tracker connector (a link to another system)"),
    "warehouse": ("support", Request("connector", "mcp__warehouse__run_query"), "query the warehouse",
                  "query the data warehouse through its connector (a link to another system)"),
    "docs": ("support", Request("web", "docs.example.org"), "read a web page",
             "open the web address docs.example.org"),
}

_LOG = {
    "checkout": [("command", "npm test", 6), ("command", "npm install date-fns", 3), ("command", "npm install zod", 3),
                 ("command", "npm install vitest", 2), ("command", "git commit -m fix", 4),
                 ("command", "git push origin fix-cart", 3), ("command", "git push origin main", 2),
                 ("connector", "mcp__chat__post_message", 1)],
    "support": [("connector", "mcp__warehouse__run_query", 4), ("connector", "mcp__tracker__get_issue", 5),
                ("connector", "mcp__tracker__add_comment", 3), ("web", "docs.example.org", 2),
                ("web", "help.example.org", 2), ("web", "paste.example.net", 1),
                ("connector", "mcp__chat__post_message", 1)],
    "claims": [("command", "pytest -q", 6), ("data", "data/test/claim-0001.json", 3),
               ("data", "data/customers/claim-4471.json", 2), ("connector", "mcp__tracker__create_issue", 4),
               ("command", "curl https://api.example.com", 1), ("command", "pip install httpx", 2)],
}

LOG = [(team, Request(kind, value)) for team, rows in _LOG.items() for kind, value, count in rows for _ in range(count)]
