"""The handoff paper, written from the run itself, and the texts for the target platform."""
from . import access, sql
from .pipeline import RULES, money

SPARK = """# Fabric notebook text (PySpark). Not run by this page.
from pyspark.sql import Window, functions as F

latest = Window.partitionBy("order_id").orderBy(F.col("updated_at").desc(), F.col("line_no").desc())
(spark.table("silver_input_orders")          # bronze rows that passed the type rules
      .withColumn("version", F.row_number().over(latest))
      .where("version = 1")
      .drop("version", "updated_at")
      .write.format("delta").mode("overwrite").saveAsTable("silver_orders"))
"""

KQL = """// KQL text for a monitoring database. Not run by this page. Assumes a table LoadChecks(run, check, ok).
LoadChecks
| summarize failed = countif(ok == false) by run
| where failed > 0
"""

MODEL = """// Power BI semantic model notes and DAX. Not run by this page.
// Relationships: gold_fact_sales[customer_id] -> gold_dim_customer[customer_id] (many to one)
//                gold_fact_sales[product_id]  -> gold_dim_product[product_id]  (many to one)
Sales = DIVIDE ( SUM ( gold_fact_sales[amount_cents] ), 100 )
Orders = DISTINCTCOUNT ( gold_fact_sales[order_id] )
// Row-level security, role "North": gold_dim_customer[region] = "North"
"""

PLATFORM = {"PySpark": SPARK, "KQL": KQL, "Power BI": MODEL}


def paper(run):
    state = "PUBLISHED" if run.published else "HELD, not to be reported from"
    out = ["# Handoff: weekly sales load", "", "Made-up client data. Written from this run.", "",
           f"**State of this load: {state}**", "", "## Reconciliation and quality", "",
           "| Check | Expected | Found | Result |", "| --- | --- | --- | --- |"]
    out += [f"| {c['label']} | {c['expected']} | {c['found']} | {'pass' if c['ok'] else 'FAIL'} |" for c in run.checks]
    failed = [c for c in run.checks if not c["ok"]]
    if failed:
        out += ["", "## Why it is held", ""]
        out += [f"- {c['label']}: {cause}" for c in failed for cause in c["causes"]]
    out += ["", "## Cleaning rules decided (confirm each with the client)", ""]
    out += [f"- [{'x' if run.rules[k] else ' '}] {label}" for k, label in RULES.items()]
    out += ["- [x] A resent order replaces the earlier one: latest updated_at wins"]
    out += ["", "## Figures" + ("" if run.published else " (draft only)"), "",
            "| Region | Month | Sales | Orders |", "| --- | --- | --- | --- |"]
    out += [f"| {r['region']} | {r['month']} | {money(r['amount_cents'])} | {r['orders']} |" for r in run.report()]
    out += ["", "## Lineage", "", "| Report column | Gold | Comes from | Source | Rule |", "| --- | --- | --- | --- | --- |"]
    out += ["| " + " | ".join(row) + " |" for row in sql.LINEAGE]
    out += ["", "## Access", ""]
    for rule in access.ROLES.values():
        masked = f"; masked: {', '.join(rule['mask'])}" if rule["mask"] else ""
        out.append(f"- {rule['label']}: {', '.join(rule['tables'])}{masked}")
    out += ["", "## Runbook", "",
            "1. Load the four files. Bronze keeps every line with its line number.",
            "2. Run the layers in the order below. Stop if any check fails; nothing is published.",
            "3. Short file: ask the source for a new export. Do not edit the source file.",
            "4. New unreadable value or unknown key: decide the rule with the client, record it here, rerun.", "",
            "| Step | Rows | ms |", "| --- | --- | --- |"]
    out += [f"| {s['step']} | {s['rows']} | {s['ms']} |" for s in run.log]
    out += ["", "## SQL as it ran (SQLite)", ""]
    for s in run.statements:
        out += [f"### {s['step']}", "```sql", s["sql"], "```", ""]
    out += ["## Open before production", "",
            "- Nothing here runs on Microsoft Fabric or Azure. The SQL, PySpark, KQL and DAX need porting and testing there.",
            "- Scheduling, alerting, secrets, Entra ID roles and capacity sizing are not set up."]
    return "\n".join(out) + "\n"
