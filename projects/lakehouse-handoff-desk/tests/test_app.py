from fastapi.testclient import TestClient

from lakehouse import samples
from lakehouse.api import app
from lakehouse.pipeline import Run

client = TestClient(app)
ALL = {"decimal_comma": True, "latest_customer": True, "unknown_member": True}


def failed(run):
    return {c["key"]: c for c in run.checks if not c["ok"]}


def cents(text):
    return int(text.replace(",", "").replace(".", ""))


def test_messy_week_is_held_and_names_each_cause():
    run = Run(samples.files("messy"), {})
    bad = failed(run)
    assert not run.published
    assert set(bad) == {"rejected", "orders", "amount", "keys", "join"}
    assert "1.234,50" in bad["rejected"]["causes"][0]
    assert bad["amount"]["causes"] == ["1,234.50 sits in lines set aside above"]
    assert bad["keys"]["causes"] == ["C03 has 2 rows, so every order of it is counted 2 times"]
    assert any("SO-1037" in c and "C09" in c for c in bad["join"]["causes"])


def test_each_rule_is_needed_and_all_three_publish():
    files = samples.files("messy")
    for rule in ALL:
        assert not Run(files, {**ALL, rule: False}).published, rule
    assert Run(files, ALL).published


def test_cut_export_stays_held_under_every_rule():
    bad = failed(Run(samples.files("cut"), ALL))
    assert "7 lines missing" in bad["lines"]["causes"][0]
    assert "7 lines never arrived" in bad["amount"]["causes"]


def test_clean_week_publishes_without_rules():
    assert Run(samples.files("clean"), {}).published


def test_one_changed_amount_holds_the_load():
    files = samples.files("clean")
    lines = files["orders"].split("\n")
    fields = lines[1].split(",")
    fields[5] = "1.00"
    lines[1] = ",".join(fields)
    assert set(failed(Run({**files, "orders": "\n".join(lines)}, {}))) == {"amount"}


def test_every_figure_traces_to_lines_that_add_up():
    files = samples.files("messy")
    body = {"files": files, "rules": ALL}
    report = client.post("/api/run", json=body).json()["report"]
    control = files["control"].split("\n")[1].split(",", 3)[3].strip('"')
    assert sum(cents(r["amount"]) for r in report) == cents(control.replace(",", ""))
    for row in report:
        t = client.post("/api/trace", json={**body, "region": row["region"], "month": row["month"]}).json()
        assert t["total"] == row["amount"] == f"{sum(cents(r['counted']) for r in t['rows']) / 100:,.2f}"
        assert len(t["rows"]) == row["orders"]
    resent = client.post("/api/trace", json={**body, "region": "South", "month": "2026-10"}).json()["rows"]
    assert any(r["order_id"] == "SO-1007" and r["versions"] == 2 for r in resent)


def test_server_enforces_roles():
    body = {"files": samples.files("messy"), "rules": ALL}

    def read(role, table, **extra):
        return client.post("/api/table", json={**body, **extra, "role": role, "table": table}).json()

    assert {r["email"] for r in read("analyst", "gold_dim_customer")["rows"] if r["email"]} == {"masked"}
    assert any("@" in r["email"] for r in read("engineer", "gold_dim_customer")["rows"])
    assert not read("analyst", "bronze_customers")["allowed"]
    assert not read("report_reader", "silver_orders")["allowed"]
    assert read("report_reader", "gold_fact_sales")["allowed"]
    assert not read("report_reader", "gold_fact_sales", rules={})["allowed"]


def test_handoff_paper_follows_the_run():
    held = client.post("/api/handoff", json={"files": samples.files("cut"), "rules": {}}).text
    assert "HELD, not to be reported from" in held and "7 lines never arrived" in held
    done = client.post("/api/handoff", json={"files": samples.files("messy"), "rules": ALL}).text
    assert "State of this load: PUBLISHED" in done and "CREATE TABLE silver_orders" in done


def test_bad_and_large_input_is_refused_plainly():
    files = samples.files("clean")
    for orders in ["a,b\n1,2\n", files["orders"] + "x\n" * 3000, samples.ORDER_HEAD + '\n"unclosed\n']:
        assert client.post("/api/run", json={"files": {**files, "orders": orders}}).status_code == 422
    assert client.post("/api/run", json={"files": {**files, "control": ""}}).status_code == 422
    assert client.post("/api/run", content=b"x" * 700_000).status_code == 413
