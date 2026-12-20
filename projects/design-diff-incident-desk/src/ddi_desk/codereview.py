"""Stage 2: code review. Line rules over a unified diff; every comment names the line and the change to make."""
import re

RULES = [
    ("retry-no-key", "high", re.compile(r"attempt|retry|while True", re.I), re.compile(r"idempoten", re.I), "needs_absent",
     "Retry loop without an idempotency key: a retried charge posts twice. Pass the request id as the key."),
    ("no-timeout", "high", re.compile(r"requests\.(get|post)\(|httpx\.(get|post)\("), re.compile(r"timeout\s*="),
     "same_line_absent", "Outbound call without a timeout: one slow vendor holds the worker. Set timeout=."),
    ("swallow", "high", re.compile(r"except\s*(Exception)?\s*:\s*(pass)?\s*$"), None, "match",
     "Exception swallowed: the failure disappears and on-call sees nothing. Log it with context and re-raise or count it."),
    ("n-plus-1", "medium", re.compile(r"for .* in .*:\s*$"), re.compile(r"SELECT|\.execute\(|\.query\("),
     "next_line_present", "Query inside a loop: one round trip per row. Fetch the set once with IN or a join."),
    ("secret", "critical", re.compile(r"(api[_-]?key|secret|password)\s*=\s*[\"'][^\"']{6,}[\"']", re.I), None,
     "match", "Credential in source: it is now in history. Move it to the environment and rotate it."),
    ("no-test", "medium", None, None, "diff_no_tests",
     "Behaviour changed with no test in the diff. Add one that fails without this change."),
]

SAMPLES = {
    "charge": {
        "label": "Charge retry loop",
        "diff": [
            ("+", "def charge(order, card):"),
            ("+", "    for attempt in range(5):"),
            ("+", "        r = requests.post(GATEWAY + '/charge', json=order.payload())"),
            ("+", "        if r.ok:"),
            ("+", "            return r.json()"),
            ("+", "    raise ChargeFailed(order.id)"),
        ],
    },
    "report": {
        "label": "Daily report query",
        "diff": [
            ("+", "def totals(customer_ids):"),
            ("+", "    out = {}"),
            ("+", "    for cid in customer_ids:"),
            ("+", "        out[cid] = db.query('SELECT sum(amount) FROM ledger WHERE customer_id = ?', cid)"),
            ("+", "    return out"),
            ("+", "API_KEY = 'sk_live_9f8e7d6c5b4a'"),
            ("+", "def safe(fn):"),
            ("+", "    try:"),
            ("+", "        return fn()"),
            ("+", "    except Exception:"),
            ("+", "        pass"),
        ],
    },
    "clean": {
        "label": "Idempotent charge, with test",
        "diff": [
            ("+", "def charge(order, card):"),
            ("+", "    for attempt in range(3):"),
            ("+", "        r = httpx.post(GATEWAY + '/charge', json=order.payload(), timeout=3.0,"),
            ("+", "                       headers={'Idempotency-Key': order.id})"),
            ("+", "        if r.is_success:"),
            ("+", "            return r.json()"),
            ("+", "        time.sleep(backoff(attempt))"),
            ("+", "    raise ChargeFailed(order.id)"),
            ("+", "def test_charge_retries_with_same_key(): ..."),
        ],
    },
}


def review(diff: list) -> list:
    text = [t for _, t in diff]
    out = []
    for rid, sev, pat, aux, mode, comment in RULES:
        if mode == "diff_no_tests":
            if not any(re.search(r"def test_|assert ", t) for t in text):
                out.append({"rule": rid, "severity": sev, "line": None, "text": comment})
            continue
        for i, t in enumerate(text, 1):
            if not pat.search(t):
                continue
            body = "\n".join(text)
            if mode == "needs_absent" and aux.search(body):
                continue
            if mode == "same_line_absent" and aux.search(t):
                continue
            if mode == "next_line_present" and not any(aux.search(x) for x in text[i:i + 2]):
                continue
            out.append({"rule": rid, "severity": sev, "line": i, "text": comment})
    rank = {"critical": 3, "high": 2, "medium": 1}
    return sorted(out, key=lambda r: (-rank[r["severity"]], r["line"] or 0))
