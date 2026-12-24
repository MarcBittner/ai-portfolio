import re
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from hashkey.main import app
from hashkey.model import DISTRIBUTIONS, Design
from hashkey.search import ladder

client = TestClient(app)
SAMPLE = client.get("/api/sample").json()


def bench(status=200, **change):
    body = {k: SAMPLE[k] for k in ("designs", "loads", "queries", "guests", "move_factor")} | change
    r = client.post("/api/bench", json=body)
    assert r.status_code == status, r.text
    return r.json()


def query(sql, runs=10):
    return [{"name": "mine", "runs": runs, "sql": sql}]


def test_guests_fill_one_distribution():
    t = bench()["tables"]["fact_order_line"]
    # 22 of 100 orders have customer -1. That key alone is 0.22 * 60 = 13.2 times an even share.
    assert t["value"] == "-1"
    assert 13.2 <= t["skew"] <= 14.6
    assert sum(t["rows"]) == 150_000_000
    assert bench(guests=0)["tables"]["fact_order_line"]["skew"] < 1.4


def test_the_ladder_starts_with_the_two_order_tables_and_the_number_kept_as_text():
    rungs = bench()["rungs"]
    assert rungs[1]["designs"]["fact_order_line"] == "HASH(order_id)"
    assert set(rungs[2]["changed"]) == {"fact_order_line", "fact_order"}
    assert rungs[2]["designs"]["fact_order"] == "HASH(order_id)"
    costs = [r["cost"] for r in rungs]
    assert costs == sorted(costs, reverse=True)
    for a, b in zip(costs, costs[1:], strict=False):
        assert a - b >= 0.01 * costs[0]


def test_the_advice_follows_the_workload():
    only_refills = [q | {"runs": 900 if "refill" in q["name"] else 0} for q in SAMPLE["queries"]]
    assert bench(queries=only_refills, guests=0)["rungs"][-1]["designs"]["fact_order_line"] == "HASH(customer_key)"
    best = bench(guests=22, designs=SAMPLE["designs"] | {"fact_order_line": "HASH(order_id)"}, queries=SAMPLE["queries"])
    assert best["rungs"][-1]["designs"]["fact_order_line"] == "HASH(order_id)"


def test_text_key_moves_until_it_is_rebuilt_as_a_number():
    pay = [q for q in SAMPLE["queries"] if q["name"].startswith("Card payments")]
    on_order = SAMPLE["designs"] | {"fact_order": "HASH(order_id)"}
    text = bench(designs=on_order, queries=pay)["rungs"][0]["queries"][0]
    number = bench(designs=on_order | {"fact_card_payment": "HASH(order_id as BIGINT)"}, queries=pay)["rungs"][0]["queries"][0]
    assert any(s["kind"] == "ShuffleMove" and "fact_card_payment" in s["text"] for s in text["steps"])
    assert not any("fact_card_payment" in s["text"] and s["kind"].endswith("Move") for s in number["steps"])


def test_the_script_keeps_the_text_that_is_no_number():
    pay = [q | {"runs": 5000} for q in SAMPLE["queries"] if q["name"].startswith("Card payments")]
    script = bench(designs=SAMPLE["designs"] | {"fact_order": "HASH(order_id)"}, queries=pay)["rungs"][-1]["script"]
    assert "TRY_CAST(order_id AS BIGINT) AS order_id" in script and "order_id AS order_id_text" in script
    # One payment in 400 carries a terminal reference: 225 sample rows, 500 to 1.
    assert "112,500 values of order_id are not numbers" in script
    assert "DISTRIBUTION = HASH(order_id)," in script


def test_the_script_swaps_only_after_the_count():
    script = bench()["rungs"][1]["script"]
    assert script.index("COUNT_BIG") < script.index("IF @old = @new") < script.index("RENAME OBJECT dbo.fact_order_line TO fact_order_line_old")
    assert "CLUSTERED COLUMNSTORE INDEX" in script


def test_cheaper_moves_change_the_total():
    assert bench(move_factor=1)["rungs"][0]["cost"] < bench(move_factor=8)["rungs"][0]["cost"]


def test_a_copied_table_costs_each_load():
    copied = SAMPLE["designs"] | {"dim_customer": "REPLICATE"}
    never, often = (bench(designs=copied, loads={"dim_customer": n})["rungs"][0] for n in (0, 100))
    assert never["copying"] == 0
    # 10,000,500 customers of 14 bytes are 0.140007 GB, times 100 loads, times 4.
    assert often["copying"] == pytest.approx(56.0028)


@pytest.mark.parametrize("sql, says", [
    ("", "write a SELECT"),
    ("SELEC 1", "syntax error"),
    ("DROP TABLE fact_order", "only one SELECT"),
    ("SELECT 1", "no FROM"),
    ("SELECT a.x FROM other a", "not in this warehouse"),
    ("SELECT nope FROM fact_order", "not in these tables"),
    ("SELECT order_id FROM fact_order o JOIN fact_order_line l ON l.order_id = o.order_id", "more than one table"),
    ("SELECT * FROM fact_order", r"instead of \*"),
    ("WITH a AS (SELECT 1) SELECT 1 FROM fact_order", "WITH are not read"),
    ("SELECT order_id FROM fact_order WHERE order_id IN (SELECT order_id FROM fact_order_line)", "subqueries"),
    ("SELECT ROW_NUMBER() OVER (ORDER BY order_id) FROM fact_order", "window functions"),
    ("SELECT read_text(payment_type) FROM fact_order", "read_text is not read"),
    ("SELECT o.order_id FROM fact_order o, dim_date d", "ON"),
    ("SELECT o.order_id FROM fact_order o JOIN dim_date d ON d.year > 1", "column = column"),
    ("SELECT COUNT(*) FROM fact_order o JOIN fact_order_line l ON l.customer_key = o.customer_key", "pairs repeated keys"),
    ("SELECT payment_type FROM fact_order WHERE payment_type = 5 / 'x'", "Could not convert"),
])
def test_what_cannot_be_costed_is_said_in_a_sentence(sql, says):
    r = client.post("/api/bench", json={"designs": SAMPLE["designs"], "queries": query(sql)})
    assert r.status_code == 422
    assert re.search(says, r.json()["message"], re.I), r.json()


def test_one_bad_query_does_not_hide_the_others():
    r = bench(queries=[*SAMPLE["queries"][:2], *query("SELECT nope FROM fact_order")])
    assert list(r["problems"]) == ["2"]
    assert len(r["rungs"][0]["queries"]) == 2


def test_t_sql_spelling_and_left_joins_are_read():
    r = bench(queries=query("""SELECT TOP 10 p.[category], COUNT_BIG(*) AS n FROM dbo.[fact_order_line] l
        LEFT JOIN dim_product p ON p.product_key = l.product_key WHERE l.is_eligible = 1 AND l.quantity > 1
        GROUP BY p.category ORDER BY n DESC;"""))
    assert r["rungs"][0]["queries"][0]["cost"] > 0


def test_wrong_designs_and_shares_are_refused():
    assert "cannot be HASH(quantity)" in bench(422, designs={"fact_order_line": "HASH(quantity)"})["message"]
    assert "cannot be REPLICATE" in bench(422, designs={"fact_order_line": "REPLICATE"})["message"]
    assert "guests" in bench(422, guests=50)["message"]
    assert "queries" in client.post("/api/bench", json={"designs": {}, "queries": []}).json()["message"]


def test_two_readers_at_once_get_their_own_answer():
    with ThreadPoolExecutor(6) as pool:
        shares = [0, 35, 10, 0, 35, 10]
        got = list(pool.map(lambda g: bench(guests=g)["tables"]["fact_order_line"]["skew"], shares))
    assert got[0] == got[3] < got[2] == got[5] < got[1] == got[4]


def test_pasted_counts():
    text = "customer_key,rows\n-1,600\n" + "\n".join(f"{k},10" for k in range(1, 541))
    r = client.post("/api/counts", json={"text": text}).json()
    # 6,000 rows, an even share is 100, and key -1 alone brings 600.
    assert r["value"] == "-1" and r["largest_key_skew"] == 6 and r["skew"] >= 6
    assert sum(r["rows"]) == 6000 and len(r["rows"]) == DISTRIBUTIONS
    assert client.post("/api/counts", json={"text": "a\t1,000\nb\t2,000"}).json()["value_rows"] in (1000, 2000)
    for bad, says in [("", "two lines"), ("x,1\ny,lots", "Line 2"), ("a,0\nb,0", "zero"), ("a,1", "two lines")]:
        r = client.post("/api/counts", json={"text": bad})
        assert r.status_code == 422 and says in r.json()["message"]


def test_a_join_of_five_tables_fits_in_the_memory():
    joined = """FROM fact_order_line l JOIN dim_product p ON p.product_key = l.product_key JOIN fact_order o ON o.order_id = l.order_id
        JOIN dim_customer c ON c.customer_key = o.customer_key JOIN dim_date d ON d.order_date_key = l.order_date_key"""
    r = bench(guests=0, queries=query(f"SELECT p.product_name, c.state, SUM(l.net_amount) AS sales {joined} GROUP BY p.product_name, c.state"))
    assert not r["problems"] and r["rungs"][0]["cost"] > 0


def test_a_query_too_large_for_the_memory_is_said_in_a_sentence():
    # Customers with accounts repeat in both tables: 1.5 million joined rows, each with wide groups.
    wide = "p.product_name, p.category, c.state, c.employer_key, c.plan_end_month, d.year, d.month, d.quarter, l.net_amount, l.quantity, o.shipping_amount"
    r = client.post("/api/bench", json={"designs": SAMPLE["designs"], "guests": 0, "queries": query(
        f"""SELECT {wide}, COUNT(*) AS n FROM fact_order_line l JOIN fact_order o ON o.customer_key = l.customer_key
        JOIN dim_customer c ON c.customer_key = l.customer_key JOIN dim_product p ON p.product_key = l.product_key
        JOIN dim_date d ON d.order_date_key = l.order_date_key GROUP BY {wide}""")})
    assert r.status_code == 200 or re.search("needs more memory than this page has|took longer than", r.json()["message"]), r.json()


def test_a_week_without_runs_offers_no_rebuild():
    r = bench(queries=[q | {"runs": 0} for q in SAMPLE["queries"]])
    assert len(r["rungs"]) == 1 and r["rungs"][0]["cost"] == 0


def test_a_rebuild_that_only_pays_together_with_another_is_still_found():
    class Pair:
        def cost(self, d):
            both = d["fact_order"].column == d["fact_order_line"].column == "order_id"
            return 10.0 if both else 100.0

    today = {n: Design.parse(v) for n, v in SAMPLE["designs"].items()}
    rungs = ladder(Pair(), today)
    assert [r["changed"] for r in rungs] == [[], ["fact_order_line", "fact_order"]]


def test_the_largest_keys_are_weighed_against_the_whole_table():
    # 100 of 1,000 rows carry one key: 6 times an even share of 16.67, not 50 times as the two pasted keys alone would say.
    r = client.post("/api/counts", json={"text": "-1,100\n7,20", "total": 1000}).json()
    assert r["largest_key_skew"] == pytest.approx(6)
    assert sum(r["rows"]) == pytest.approx(1000) and r["other_rows"] == 880 and r["empty"] == 0
    r = client.post("/api/counts", json={"text": "-1,100\n7,20", "total": 119})
    assert r.status_code == 422 and "120 rows" in r.json()["message"]


def test_the_same_key_twice_is_one_key():
    r = client.post("/api/counts", json={"text": "a,30\nb,10\na,30"}).json()
    # 60 of 70 rows are a: 60 / (70 / 60).
    assert r["keys"] == 2 and r["largest_key_skew"] == pytest.approx(3600 / 70)


def test_input_of_the_wrong_size_is_named_in_plain_words():
    r = bench(queries=[*SAMPLE["queries"][:1], *query("SELECT " + "x" * 5000)])
    assert "longer than 4,000 characters" in r["problems"]["1"]
    too_long = client.post("/api/counts", json={"text": "a,1\n" * 200_000}).json()["message"]
    assert too_long == "The pasted list is longer than 600,000 characters. Paste fewer keys."
    assert client.post("/api/counts", json={"text": "a,1\nb,2", "total": 0}).json()["message"] == "Rows in the whole table: write a whole number above 0."


def test_health():
    assert client.get("/health").json() == {"ok": True}


def test_the_steps_the_readme_promises():
    first = bench()
    lines = first["tables"]["fact_order_line"]["rows"]
    assert round(100 * max(lines) / sum(lines), 1) == 23.1
    assert [round(r["cost"]) for r in (first["rungs"][0], first["rungs"][2])] == [1_313, 108]
    again = bench(designs=first["rungs"][2]["designs"])["rungs"][2]
    assert again["designs"]["fact_card_payment"] == "HASH(order_id as BIGINT)"
    refill = [q | {"runs": 3000} if "refill" in q["name"] else q for q in SAMPLE["queries"]]
    assert "fact_order_line" not in bench(guests=0, queries=refill)["rungs"][-1]["changed"]
