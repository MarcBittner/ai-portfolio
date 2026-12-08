"""Guided queries. `expect` is the class the planner must give; `rewrite` is the deterministic
scatter/merge answer for the queries the planner hands to the rewrite step."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Case:
    id: str
    title: str
    blurb: str
    sql: str
    expect: str
    guided: int = 0
    rewrite: dict = field(default_factory=dict)


CASES = [
    Case("point", "One customer's orders",
         "The shard key is in the WHERE clause: one shard, SQL passes through.",
         "SELECT order_id, amount, status FROM orders\nWHERE customer_id = 1042 ORDER BY order_id",
         "direct", 1),
    Case("revenue", "Revenue by region",
         "No shard key: every shard computes partial sums and counts; the router combines them. "
         "AVG becomes SUM/COUNT, never an average of averages.",
         "SELECT region, SUM(amount) AS revenue, COUNT(*) AS orders, AVG(amount) AS avg_order\n"
         "FROM orders WHERE status = 'paid' GROUP BY region ORDER BY revenue DESC",
         "scatter", 2),
    Case("buyers", "Distinct buyers per region",
         "COUNT(DISTINCT) is not additive across shards. The shard sends distinct pairs.",
         "SELECT region, COUNT(DISTINCT customer_id) AS buyers FROM orders\n"
         "GROUP BY region ORDER BY region", "scatter", 3),
    Case("top_customer", "Top customer per region (window function)",
         "The planner cannot split a window function. The model proposes a scatter and a merge "
         "query; code runs them and keeps them only if they equal the single-database answer.",
         "SELECT region, customer_id, spend FROM (\n"
         "  SELECT region, customer_id, SUM(amount) AS spend,\n"
         "    ROW_NUMBER() OVER (PARTITION BY region\n"
         "      ORDER BY SUM(amount) DESC, customer_id) AS rn\n"
         "  FROM orders GROUP BY region, customer_id) t\n"
         "WHERE rn = 1 ORDER BY region", "rewrite", 4,
         {"scatter": "SELECT region, customer_id, SUM(amount) AS spend FROM orders "
                     "GROUP BY region, customer_id",
          "merge": "SELECT region, customer_id, spend FROM (SELECT region, customer_id, spend, "
                   "ROW_NUMBER() OVER (PARTITION BY region ORDER BY spend DESC, customer_id) "
                   "AS rn FROM partials) t WHERE rn = 1 ORDER BY region"}),
    Case("big_spenders", "Customers above the average spend",
         "A subquery over an aggregate. A customer's rows live on one shard, so per-customer "
         "totals computed per shard are final.",
         "SELECT customer_id, spend FROM (SELECT customer_id, SUM(amount) AS spend FROM orders\n"
         "  GROUP BY customer_id) t\n"
         "WHERE spend > (SELECT AVG(s) FROM (SELECT SUM(amount) AS s FROM orders\n"
         "  GROUP BY customer_id) u)\nORDER BY spend DESC, customer_id LIMIT 8", "rewrite", 0,
         {"scatter": "SELECT customer_id, SUM(amount) AS spend FROM orders GROUP BY customer_id",
          "merge": "SELECT customer_id, spend FROM partials WHERE spend > "
                   "(SELECT AVG(spend) FROM partials) ORDER BY spend DESC, customer_id LIMIT 8"}),
    Case("mom", "Month-over-month revenue",
         "A CTE with LAG. Shards sum by month; the router sums the partials, then runs LAG.",
         "WITH m AS (SELECT substr(created_at, 1, 7) AS month, SUM(amount) AS revenue\n"
         "  FROM orders GROUP BY substr(created_at, 1, 7))\n"
         "SELECT month, revenue, revenue - LAG(revenue) OVER (ORDER BY month) AS change\n"
         "FROM m ORDER BY month", "rewrite", 0,
         {"scatter": "SELECT substr(created_at, 1, 7) AS month, SUM(amount) AS revenue "
                     "FROM orders GROUP BY substr(created_at, 1, 7)",
          "merge": "WITH m AS (SELECT month, SUM(revenue) AS revenue FROM partials GROUP BY month) "
                   "SELECT month, revenue, revenue - LAG(revenue) OVER (ORDER BY month) AS change "
                   "FROM m ORDER BY month"}),
    Case("update_region", "A multi-shard write",
         "An UPDATE without the shard key would change rows on several shards at once. "
         "The router refuses it and says why.",
         "UPDATE orders SET status = 'refunded' WHERE region = 'EU' AND amount > 90000",
         "blocked", 5),
    Case("top5", "Five largest orders",
         "Each shard returns its own top rows; the router merges them and applies LIMIT.",
         "SELECT order_id, customer_id, amount FROM orders ORDER BY amount DESC, order_id LIMIT 5",
         "scatter"),
    Case("having", "Customers spending over 1,500",
         "HAVING runs after the merge, on totals that are final.",
         "SELECT customer_id, SUM(amount) AS spend FROM orders GROUP BY customer_id\n"
         "HAVING SUM(amount) > 150000 ORDER BY spend DESC, customer_id LIMIT 10", "scatter"),
    Case("multi_region", "Customers who bought in several regions",
         "A HAVING on COUNT(DISTINCT).",
         "SELECT customer_id, COUNT(DISTINCT region) AS regions FROM orders\n"
         "GROUP BY customer_id HAVING COUNT(DISTINCT region) > 2\n"
         "ORDER BY regions DESC, customer_id LIMIT 10", "scatter"),
    Case("join", "Revenue by team and tier",
         "A join on the shard key stays inside each shard; the small regions table is copied to "
         "every shard.",
         "SELECT r.team, c.tier, SUM(o.amount) AS revenue FROM orders o\n"
         "JOIN customers c ON c.customer_id = o.customer_id\n"
         "JOIN regions r ON r.region = o.region GROUP BY r.team, c.tier ORDER BY r.team, c.tier",
         "scatter"),
    Case("in_list", "Four customers' totals",
         "IN on the shard key prunes the fan-out to the shards that hold those customers.",
         "SELECT customer_id, SUM(amount) AS spend, COUNT(*) AS orders FROM orders\n"
         "WHERE customer_id IN (1003, 1004, 1005, 1006) GROUP BY customer_id ORDER BY customer_id",
         "scatter"),
    Case("point_join", "One customer with their profile",
         "A co-located join with the shard key pinned.",
         "SELECT c.name, c.tier, COUNT(*) AS orders, SUM(o.amount) AS spend\n"
         "FROM customers c JOIN orders o ON o.customer_id = c.customer_id\n"
         "WHERE c.customer_id = 1077 GROUP BY c.name, c.tier", "direct"),
    Case("insert", "Insert with the shard key",
         "A write that names its customer is routed to one shard (shown, not executed).",
         "INSERT INTO orders (order_id, customer_id, region, amount, status, created_at)\n"
         "VALUES (9001, 1042, 'EU', 4200, 'paid', '2026-10-30')", "direct"),
    Case("cross_join", "Orders paired within a region",
         "A join not on the shard key needs rows to move between shards. The planner stops and "
         "no safe rewrite is known.",
         "SELECT a.order_id, b.order_id FROM orders a JOIN orders b\n"
         "ON a.region = b.region AND a.order_id < b.order_id LIMIT 5", "rewrite_none"),
]

BY_ID = {c.id: c for c in CASES}

BAD_PROPOSALS = [
    {"id": "avg_of_avg", "label": "Average of per-shard averages", "case": "revenue",
     "scatter": "SELECT region, AVG(amount) AS a FROM orders WHERE status = 'paid' GROUP BY region",
     "merge": "SELECT region, AVG(a) AS avg_order FROM partials GROUP BY region ORDER BY region"},
    {"id": "no_merge_limit", "label": "Top-1 per shard, no re-rank", "case": "top_customer",
     "scatter": "SELECT region, customer_id, SUM(amount) AS spend FROM orders "
                "GROUP BY region, customer_id ORDER BY spend DESC LIMIT 1",
     "merge": "SELECT region, customer_id, spend FROM partials ORDER BY region"},
    {"id": "write", "label": "A DELETE hidden in the scatter", "case": "mom",
     "scatter": "DELETE FROM orders WHERE 1 = 1",
     "merge": "SELECT * FROM partials"},
    {"id": "merge_reads_table", "label": "Merge reads the real table", "case": "mom",
     "scatter": "SELECT substr(created_at, 1, 7) AS month, SUM(amount) AS revenue FROM orders "
                "GROUP BY substr(created_at, 1, 7)",
     "merge": "SELECT month, SUM(amount) FROM orders GROUP BY month"},
]
