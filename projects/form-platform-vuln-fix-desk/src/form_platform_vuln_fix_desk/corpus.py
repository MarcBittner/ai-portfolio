"""Hand-labelled snippets, separate from the platform code, used to score a scanner configuration."""

CASES = [
    ("string SQL", 'def a(db, x):\n    db.execute("SELECT 1 FROM forms WHERE id = " + x)\n', ["SQL001"]),
    ("format SQL", 'def a(db, x):\n    db.execute("DELETE FROM forms WHERE id = {}".format(x))\n', ["SQL001"]),
    ("bound SQL", 'def a(db, x):\n    db.execute("SELECT 1 FROM forms WHERE id = ?", (x,))\n', []),
    ("unscoped read", 'def a(db, x):\n    db.execute("SELECT * FROM submissions WHERE id = ?", (x,))\n', ["TEN001"]),
    ("scoped read", 'def a(db, t):\n    db.execute("SELECT * FROM submissions WHERE tenant_id = ?", (t,))\n', []),
    ("raw outbound", "def a(http, url):\n    http.post(url, {})\n", ["NET001"]),
    ("checked outbound", "def a(http, r, url):\n    if check_destination(r, url):\n        return\n    http.post(url, {})\n", []),
    ("unsigned callback", 'def paid_callback(db, body):\n    db.execute("UPDATE invoices SET paid = 1 WHERE id = ?", (body,))\n', ["SIG001"]),
    ("signed callback", 'def paid_callback(db, a, b):\n    if hmac.compare_digest(a, b):\n        db.execute("UPDATE invoices SET paid = 1")\n', []),
    ("literal key", 'API_KEY = "sk-not-a-real-value"\n', ["SEC001"]),
    ("header name", 'TOKEN_HEADER = "X-Token"\n', []),
    ("key from environment", 'API_KEY = os.environ["API_KEY"]\n', []),
]
