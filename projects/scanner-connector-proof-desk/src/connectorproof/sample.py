"""Two exports of an invented in-house code scanner, a day apart. The second run lost one repository to a timeout."""

import hashlib
import json

CHECKS = {
    "SQL-014": ("Query built from user input", "P1", 'cur.execute("SELECT * FROM {t} WHERE id=" + {v})'),
    "XSS-003": ("Output is not escaped", "P2", "return render(raw({v}))"),
    "AUTH-021": ("Route has no permission check", "P1", "@route('/{t}/<{v}>')"),
    "TLS-007": ("Certificate check is switched off", "P2", "get({t}_url, verify=False, params={v})"),
    "LOG-011": ("Personal data written to the log", "P3", "log.info('{t} %s', {v})"),
    "DEP-030": ("Library with a known flaw", "P3", "{t}=={v}"),
    "CFG-002": ("Debug mode left on", "P4", "{t}_DEBUG = {v}"),
}
# repository: (team, findings)
REPOS = {"billing-api": ("payments", 30), "member-portal": ("web", 26), "ledger-jobs": ("payments", 24), "edge-gateway": ("platform", 20), "mobile-bff": ("mobile", 18)}
TIMED_OUT = "mobile-bff"
FIXED = {("billing-api", 3), ("billing-api", 11), ("member-portal", 5), ("member-portal", 20), ("ledger-jobs", 7), ("ledger-jobs", 15), ("edge-gateway", 2), ("edge-gateway", 9)}
NEW = [("billing-api", "SQL-014"), ("member-portal", "XSS-003"), ("ledger-jobs", "TLS-007"), ("edge-gateway", "AUTH-021"), ("edge-gateway", "SQL-014")]
NOUNS = ["invoice", "member", "refund", "ledger", "token", "address", "payout", "session"]


def issue(repo: str, n: int, check: str, run: str, shift: int = 0, new: bool = False) -> dict:
    title, grade, code = CHECKS[check]
    file_no = n // 4
    # Findings sit in fours in one file: two functions, each holding two of the same kind.
    function = f"{'add' if new else 'load' if n % 4 < 2 else 'save'}_{NOUNS[(file_no + len(repo)) % 8]}"
    evidence = code.format(t=NOUNS[file_no % 8], v=f"{'new' if new else 'arg'}{n % 2}")
    if (repo, n) == ("ledger-jobs", 9):
        evidence = 'connect(user="batch", password="Tr4ining-only-9")'
    if (repo, n) == ("billing-api", 16):
        evidence = 'client(key_id="AKIAIOSFODNN7EXAMPLE")'
    return {
        "uid": hashlib.sha1(f"{run}{repo}{n}{new}".encode()).hexdigest()[:12],
        "check": {"id": check, "headline": title},
        "repo": repo,
        "file": f"src/{NOUNS[file_no % 8]}_{'views' if file_no % 2 else 'store'}.py",
        "line": 20 + (n % 4) * 23 + file_no * 6 + shift,
        "function": function,
        "grade": grade,
        "team": REPOS[repo][0],
        "evidence": evidence,
        "found_at": run,
    }


def build() -> tuple[str, str]:
    first, second = "2026-12-14T02:10:00Z", "2026-12-15T02:10:00Z"
    names = list(CHECKS)
    a, b = [], []
    for repo, (_, count) in REPOS.items():
        for n in range(count):
            check = names[(n // 4 + len(repo)) % len(names)]
            a.append(issue(repo, n, check, first))
            if repo != TIMED_OUT and (repo, n) not in FIXED:
                # Someone added seven lines near the top of every second file.
                b.append(issue(repo, n, check, second, shift=7 if (n // 4) % 2 == 0 else 0))
    for i, (repo, check) in enumerate(NEW):
        extra = issue(repo, 40 + i * 4, check, second, new=True)
        if i >= 3:
            extra["grade"] = "BLOCKER"
        b.append(extra)

    def export(run: str, issues: list[dict], lost: str | None) -> str:
        targets = [{"repo": r, "state": "timed_out" if r == lost else "complete"} for r in REPOS]
        return json.dumps({"scan": {"tool": "house-lint 4.2", "finished_at": run, "targets": targets}, "issues": issues}, indent=1)

    return export(first, a, None), export(second, b, TIMED_OUT)
