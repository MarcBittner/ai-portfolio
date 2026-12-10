"""Twelve repeatable repository tasks in a fictional monorepo, three per class.

Each task is one function to fix, with a hidden test table, the team rule the agent has to know
and the file that explains the intent. `naive` is the plausible wrong answer an agent writes
when that knowledge never reached its context.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    id: str
    cls: str
    title: str
    path: str
    signature: str
    params: tuple[str, ...]
    good: str
    naive: str
    tests: tuple[tuple[tuple, object], ...]
    rule: str  # id of the AGENTS.md section the task depends on
    reference: str  # what the neighbouring file says
    reference_tokens: int = 700


CLASSES = {"conventions": "House conventions", "bugfix": "Bug fixes",
           "migration": "Data migrations", "pipeline": "CI and deploy"}

# AGENTS.md, section by section: (title, tokens, text)
RULES = {
    "money": ("Money", 260, "Money is integer cents. Discounts round half up, never banker's rounding."),
    "ids": ("Public ids", 220, "Public user ids are 'usr_' followed by the number zero-padded to 8 digits."),
    "api": ("API limits", 240, "Every list endpoint clamps page size to the range 1..200."),
    "testing": ("Testing", 300, "A token is already invalid at its expiry instant. Empty input is valid input."),
    "migrations": ("Migrations", 380, "Expand then contract: read the old column until the backfill is done. 0 and empty are real values, only None means missing."),
    "pipeline": ("CI and deploy", 360, "A deploy needs green tests and one approval. Cache keys include the OS. Retry delay is capped at 30 seconds."),
    "history": ("Team history and style essay", 1400, "Background on how the team came to work this way."),
}

TASKS = (
    Task("T01", "conventions", "Line total with a percentage discount", "billing/total.py",
         "line_total(price_cents, qty, discount_pct)", ("price_cents", "qty", "discount_pct"),
         "(price_cents * qty * (100 - discount_pct) + 50) // 100",
         "round(price_cents * qty * (1 - discount_pct / 100))",
         (((1000, 2, 10), 1800), ((5, 1, 50), 3), ((25, 1, 50), 13), ((199, 3, 0), 597)),
         "money", "invoice.py sums line totals as integer cents.", 500),
    Task("T02", "conventions", "Format a public user id", "accounts/ids.py",
         "public_id(n)", ("n",), "'usr_' + str(n).zfill(8)", "'user-' + str(n)",
         (((7,), "usr_00000007"), ((12345678,), "usr_12345678")),
         "ids", "router.py rejects ids that do not match usr_ plus eight digits.", 600),
    Task("T03", "conventions", "Clamp the page size", "api/paging.py",
         "page_size(requested)", ("requested",), "max(1, min(requested, 200))", "min(requested, 100)",
         (((50,), 50), ((0,), 1), ((150,), 150), ((999,), 200)),
         "api", "client.py asks for 150 rows per page when exporting.", 500),
    Task("T04", "bugfix", "Token accepted at its expiry second", "auth/expiry.py",
         "is_expired(now, expires_at)", ("now", "expires_at"), "now >= expires_at", "now > expires_at",
         (((10, 20), False), ((20, 20), True), ((21, 20), True)),
         "testing", "test_session.py expects a refresh exactly at expires_at.", 900),
    Task("T05", "bugfix", "Average crashes on an empty list", "metrics/mean.py",
         "mean(values)", ("values",), "sum(values) / len(values) if values else 0",
         "sum(values) / len(values)",
         ((([2, 4],), 3), (([],), 0), (([5],), 5)),
         "testing", "dashboard.py calls mean() for teams with no builds yet.", 800),
    Task("T06", "bugfix", "Duplicate accounts from untrimmed email", "accounts/email.py",
         "normalize(email)", ("email",), "email.strip().lower()", "email.lower()",
         ((("A@x.io",), "a@x.io"), (("  b@x.io ",), "b@x.io")),
         "testing", "signup.py passes raw form input, spaces included.", 1100),
    Task("T07", "migration", "Show a name while the backfill runs", "profile/name.py",
         "shown_name(display_name, name)", ("display_name", "name"), "display_name or name", "display_name",
         ((("Ada L", "ada"), "Ada L"), ((None, "ada"), "ada"), (("", "bo"), "bo")),
         "migrations", "backfill.py has copied only 40% of rows to display_name.", 1000),
    Task("T08", "migration", "Read the new price column behind a flag", "billing/read.py",
         "read_price(use_new, old, new)", ("use_new", "old", "new"),
         "new if use_new and new is not None else old", "new if use_new else old",
         (((False, 5, 9), 5), ((True, 5, 9), 9), ((True, 5, None), 5), ((True, 5, 0), 0)),
         "migrations", "dual_write.py writes new only for rows touched since Monday.", 900),
    Task("T09", "migration", "Move timeouts from seconds to milliseconds", "config/timeout.py",
         "timeout(timeout_s, timeout_ms)", ("timeout_s", "timeout_ms"),
         "timeout_ms if timeout_ms is not None else timeout_s * 1000", "timeout_ms or timeout_s * 1000",
         (((3, None), 3000), ((3, 500), 500), ((3, 0), 0)),
         "migrations", "worker.py treats a timeout of 0 as 'do not wait'.", 700),
    Task("T10", "pipeline", "Cap the retry delay", "ci/retry.py",
         "retry_delay(attempt)", ("attempt",), "min(30, attempt * 5)", "attempt * 5",
         (((1,), 5), ((6,), 30), ((20,), 30)),
         "pipeline", "runner.py gives up on a job after 60 seconds of silence.", 600),
    Task("T11", "pipeline", "Cache restores the wrong platform's build", "ci/cache.py",
         "cache_key(lock_hash, os_name)", ("lock_hash", "os_name"), "lock_hash + '-' + os_name", "lock_hash",
         ((("ab12", "linux"), "ab12-linux"), (("ab12", "mac"), "ab12-mac")),
         "pipeline", "matrix.yml builds the same lockfile on linux and mac.", 800),
    Task("T12", "pipeline", "Deploy gate lets unreviewed changes through", "deploy/gate.py",
         "can_deploy(tests_pass, approvals)", ("tests_pass", "approvals"),
         "tests_pass and approvals >= 1", "tests_pass",
         (((True, 1), True), ((True, 0), False), ((False, 2), False)),
         "pipeline", "audit.py requires a named approver on every production deploy.", 900),
)
BY_ID = {t.id: t for t in TASKS}
