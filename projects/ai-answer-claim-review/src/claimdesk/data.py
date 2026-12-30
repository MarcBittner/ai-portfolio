"""Made-up questions and AI answers, each split into claims, with the reference review."""
from claimdesk import snippets as s

PY_DEFAULTS = "https://docs.python.org/3/tutorial/controlflow.html#default-argument-values"
PY_SQL = "https://docs.python.org/3/library/sqlite3.html#how-to-use-placeholders-to-bind-values-in-sql-queries"
PY_BISECT = "https://docs.python.org/3/library/bisect.html"
RFC_IDEMPOTENT = "https://www.rfc-editor.org/rfc/rfc9110#section-9.2.2"
RFC_429 = "https://www.rfc-editor.org/rfc/rfc6585#section-4"


def claim(cid, text, label, severity, why, source="", probe=None):
    return {"id": cid, "text": text, "label": label, "severity": severity, "why": why, "source": source, "probe": probe}


ANSWERS = [
    {
        "id": "defaults",
        "title": "Python: a default list argument",
        "question": "I want a function that adds a tag to a list, and starts a new list when none is given. How?",
        "code": [s.add_tag],
        "claims": [
            claim("d1", "A [] default is created again on every call, so each call starts with an empty list.",
                  "wrong", "major", "The default is made once, when the function is defined. Later calls share it.",
                  PY_DEFAULTS, s.probe_add_tag),
            claim("d2", "If you pass your own list as tags, the function appends to that list and returns it.",
                  "accurate", "none", "The list is passed by reference and append changes it in place."),
            claim("d3", "This is the fastest way to build a list of tags in Python.",
                  "unsupported", "minor", "No measurement, comparison or source is given."),
        ],
    },
    {
        "id": "sql",
        "title": "SQL: looking a user up by name",
        "question": "Is this a safe way to look a user up by the name typed into a form? I use sqlite3.",
        "code": [s.find_user],
        "claims": [
            claim("q1", "The quotes around {name} keep the query safe, whatever the visitor types.",
                  "wrong", "critical", "A quote in the input ends the string and the rest is read as SQL (injection).",
                  PY_SQL, s.probe_find_user),
            claim("q2", "A ? placeholder with the value passed separately is the way to bind input.",
                  "accurate", "none", "This is what the sqlite3 documentation tells you to do.", PY_SQL),
            claim("q3", "The same ? placeholder also works for a table name.",
                  "wrong", "major", "Placeholders bind values only, not table or column names.",
                  PY_SQL, s.probe_table_placeholder),
        ],
    },
    {
        "id": "search",
        "title": "Algorithms: binary search",
        "question": "Write a binary search that returns the index of a value in a sorted list, or -1.",
        "code": [s.binary_search],
        "claims": [
            claim("b1", "The function finds any value that is in a sorted list.",
                  "wrong", "major", "The loop stops when lo equals hi, so that last candidate is never compared.",
                  PY_BISECT, s.probe_binary_search),
            claim("b2", "Binary search needs O(log n) comparisons.",
                  "accurate", "none", "The range is halved on every step."),
            claim("b3", "The list has to be sorted first.",
                  "accurate", "none", "Halving the range is only valid on sorted data.", PY_BISECT),
        ],
    },
    {
        "id": "retries",
        "title": "HTTP: retrying failed requests",
        "question": "Our payment client sometimes times out. Should it just retry?",
        "code": [],
        "claims": [
            claim("h1", "Retrying a POST is always safe, because HTTP defines POST as idempotent.",
                  "wrong", "critical", "RFC 9110 does not list POST as idempotent: a retry can charge twice.",
                  RFC_IDEMPOTENT),
            claim("h2", "A 429 response may carry a Retry-After header that says how long to wait.",
                  "accurate", "none", "RFC 6585 allows the header on 429.", RFC_429),
            claim("h3", "With three retries the payment is certain to go through exactly once.",
                  "unsupported", "major", "Nothing shown gives exactly-once. It would need a key the server checks."),
        ],
    },
]
