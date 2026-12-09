"""AI-written changes with planted, labelled defects. Diff lines start with '+', '-' or ' '."""


def _pr(pid, service, title, defect, bad_line, code):
    return {"id": pid, "service": service, "title": title, "defect": defect, "bad_line": bad_line,
            "diff": code.strip("\n").split("\n")}


PRS = [
    _pr("PR-412", "billing-api", "Retry card charges on gateway timeout", "double-effect", 4, """
 def charge(order):
+    for attempt in range(3):
+        try:
+            return gateway.post("/charges", json={"amount": order.total}, timeout=5)
+        except GatewayTimeout:
+            log.warning("charge timed out, retrying %s", order.id)
+    raise ChargeFailed(order.id)
+
+def test_charge_retries(gateway):
+    gateway.fail_once()
+    assert charge(order()).ok
"""),
    _pr("PR-415", "webhook-relay", "Deliver webhooks to customer URLs", "missing-timeout", 2, """
 def deliver(hook, event):
+    resp = requests.post(hook.url, json=event.payload)
+    resp.raise_for_status()
+    mark_delivered(event.id)
+
+def test_deliver(server):
+    deliver(server.hook, event())
"""),
    _pr("PR-418", "invoice-worker", "Keep the worker alive on bad invoices", "swallowed-error", 5, """
 def run(batch):
     for inv in batch:
+        try:
+            render_and_send(inv)
+        except Exception:
+            pass
         ack(inv)
+
+def test_run_survives_bad_invoice():
+    run([bad_invoice()])
"""),
    _pr("PR-421", "plans-service", "Search plans by name", "sql-injection", 2, """
 def search(db, name):
+    sql = f"SELECT * FROM plans WHERE name LIKE '%{name}%'"
+    return db.execute(sql).fetchall()
+
+def test_search(db):
+    assert search(db, "pro")
"""),
    _pr("PR-423", "usage-meter", "Push usage to the analytics vendor", "secret", 1, """
+API_KEY = "sk_live_EXAMPLEEXAMPLEEXAMPLE"
+
+def push(rows):
+    http.post(URL, json=rows, headers={"authorization": API_KEY}, timeout=5)
+
+def test_push(http):
+    push([])
"""),
    _pr("PR-427", "billing-api", "Apply proration on plan change", "money-float", 2, """
 def prorate(price_cents, days_left, days_in_month):
+    amount = price_cents / 100 * (days_left / days_in_month)
+    return int(amount * 100)
+
+def test_prorate():
+    assert prorate(3000, 15, 30) == 1500
"""),
    _pr("PR-430", "export-jobs", "Delete expired exports", "wrong-condition", 3, """
 def cleanup(store, now):
+    for f in store.list():
+        if f.expires_at > now:
+            store.delete(f.key)
+
+def test_cleanup_runs(store):
+    cleanup(store, now())
"""),
    _pr("PR-433", "plans-service", "Cache plan lookups", "clean", 0, """
+@lru_cache(maxsize=256)
+def plan_name(plan_id: str) -> str:
+    return repo.get(plan_id).name
+
+def test_plan_name_is_cached(repo):
+    plan_name("p1")
+    plan_name("p1")
+    assert repo.calls == 1
"""),
    _pr("PR-436", "usage-meter", "Validate usage quantity", "clean", 0, """
 def record(account, quantity):
+    if quantity < 0:
+        raise ValueError("quantity must not be negative")
     repo.add(account, quantity)
+
+def test_rejects_negative():
+    with pytest.raises(ValueError):
+        record("a1", -1)
"""),
    _pr("PR-439", "invoice-worker", "Fetch tax rates from the tax service", "clean", 0, """
+def tax_rate(region):
+    resp = requests.get(f"{TAX_URL}/rates/{region}", timeout=3)
+    resp.raise_for_status()
+    return Decimal(resp.json()["rate"])
+
+def test_tax_rate(server):
+    assert tax_rate("CA") > 0
"""),
]

BY_ID = {p["id"]: p for p in PRS}
