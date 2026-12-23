"""Writes the Databricks Asset Bundle for the domain from the same rules the desk ran."""

import textwrap

import yaml

from . import model

SCHEMA = "main.orders"


def databricks_yml() -> str:
    return yaml.safe_dump({
        "bundle": {"name": "orders-domain"},
        "variables": {"landing_path": {"default": "/Volumes/main/orders/landing"},
                      "deploy_principal": {"description": "Service principal that runs prod"}},
        "resources": {
            "pipelines": {"orders_medallion": {
                "name": "orders-medallion", "catalog": "main", "schema": "orders", "serverless": True,
                "libraries": [{"file": {"path": "src/pipeline.py"}}],
                "configuration": {"landing_path": "${var.landing_path}"}}},
            "jobs": {"orders_daily": {
                "name": "orders-daily",
                "schedule": {"quartz_cron_expression": "0 0 5 * * ?", "timezone_id": "UTC"},
                "tasks": [{"task_key": "refresh", "pipeline_task": {
                    "pipeline_id": "${resources.pipelines.orders_medallion.id}"}}]}}},
        "targets": {"dev": {"mode": "development", "default": True},
                    "prod": {"mode": "production",
                             "run_as": {"service_principal_name": "${var.deploy_principal}"}}},
    }, sort_keys=False)


def pipeline_py() -> str:
    expect = "{" + ", ".join(f'"{n}": "{c}"' for n, c in model.EXPECTATIONS if "SELECT" not in c) + "}"
    silver_sql = model.SILVER_ORDERS.split("WHERE")[0].strip()
    return textwrap.dedent('''\
        from pyspark import pipelines as dp

        LANDING = spark.conf.get("landing_path")


        def auto_loader(folder):
            return (spark.readStream.format("cloudFiles")
                    .option("cloudFiles.format", "csv")
                    .option("header", "true")
                    .load(f"{{LANDING}}/{{folder}}")
                    .selectExpr("*", "_metadata.file_name AS source_file"))


        @dp.table
        def bronze_orders():
            return auto_loader("orders")


        @dp.table
        def bronze_customers():
            return auto_loader("customers")


        @dp.materialized_view
        def silver_customers():
            return spark.sql("""{customers}""")


        @dp.materialized_view
        def latest_orders():
            return spark.sql("""{latest}""")


        @dp.materialized_view
        @dp.expect_all_or_drop({expect})
        def silver_orders():
            orders = spark.sql("""{silver}""")
            known = spark.read.table("silver_customers").select("customer_id").distinct()
            return orders.join(known, "customer_id", "left_semi")


        @dp.materialized_view
        def gold_daily_revenue():
            return spark.sql("""{gold}""")
        ''').format(customers=model.SILVER_CUSTOMERS.strip(), latest=model.LATEST_ORDERS.strip(),
                    silver=silver_sql, gold=model.GOLD.strip(), expect=expect)


def governance_sql(classes: dict) -> str:
    out = [f"GRANT USE SCHEMA ON SCHEMA {SCHEMA} TO `orders_analysts`;",
           f"CREATE OR REPLACE FUNCTION {SCHEMA}.region_filter(region STRING)",
           "RETURN is_account_group_member('orders_finance') OR is_account_group_member('orders_data_owners')",
           "    OR is_account_group_member(CONCAT('orders_sales_', region));",
           (f"ALTER MATERIALIZED VIEW {SCHEMA}.silver_customers SET ROW FILTER {SCHEMA}.region_filter "
            "ON (region);")]
    for column, cls in classes.items():
        if cls is None:
            out.append(f"-- {column}: NOT CLASSIFIED, promotion is blocked")
            continue
        out.append(f"ALTER MATERIALIZED VIEW {SCHEMA}.silver_customers ALTER COLUMN {column} "
                   f"SET TAGS ('classification' = '{cls}');")
        if cls in model.GROUPS:
            masked = "CONCAT('***@', split_part(v, '@', 2))" if column == "email" else "'***'"
            owners = "is_account_group_member('orders_data_owners')"
            if cls == "confidential":
                owners += " OR is_account_group_member('orders_finance')"
            out.append(f"CREATE OR REPLACE FUNCTION {SCHEMA}.mask_{column}(v STRING)\n"
                       f"RETURN CASE WHEN {owners} THEN v ELSE {masked} END;")
            out.append(f"ALTER MATERIALIZED VIEW {SCHEMA}.silver_customers ALTER COLUMN {column} "
                       f"SET MASK {SCHEMA}.mask_{column};")
    out.append(f"GRANT SELECT ON SCHEMA {SCHEMA} TO `orders_analysts`;")
    return "\n".join(out) + "\n"


def deploy_yml() -> str:
    return textwrap.dedent('''\
        name: deploy-orders-domain
        on:
          push:
            branches: [main]
        permissions:
          id-token: write
          contents: read
        jobs:
          validate:
            runs-on: self-hosted
            steps:
              - uses: actions/checkout@v4
              - uses: databricks/setup-cli@main
              - run: databricks bundle validate -t prod
          deploy:
            needs: validate
            runs-on: self-hosted
            environment: prod  # required reviewers: the data owner
            env:
              DATABRICKS_AUTH_TYPE: github-oidc
              DATABRICKS_HOST: ${{ vars.DATABRICKS_HOST }}
              DATABRICKS_CLIENT_ID: ${{ vars.DEPLOY_PRINCIPAL_ID }}
            steps:
              - uses: actions/checkout@v4
              - uses: databricks/setup-cli@main
              - run: databricks bundle deploy -t prod --var deploy_principal=${{ vars.DEPLOY_PRINCIPAL_ID }}
        ''')


def files(classes: dict) -> dict[str, str]:
    return {"databricks.yml": databricks_yml(), "src/pipeline.py": pipeline_py(),
            "governance.sql": governance_sql(classes), ".github/workflows/deploy.yml": deploy_yml()}
