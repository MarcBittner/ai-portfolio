"""Standards and synthetic fixtures for a retail shelf-analytics warehouse."""

from __future__ import annotations

import hashlib
import json

TITLE = "Retail shelf-analytics mart desk"
TAGLINE = (
    "A retail shelf-intelligence platform ingests product catalogs, planograms, store scans, "
    "Jira issues and web analytics into a warehouse, builds dbt-style marts for AI and BI tools, "
    "traces inbound feeds and client extracts, runs data-quality tests, enforces role-based "
    "access with PII masking, and holds query cost under budget with governed metric definitions."
)
INPUT_LABEL = "Warehouse control console"
MAX_TOKENS = 80

# --- raw tables -------------------------------------------------------------

RAW_DDL = {
    "raw_postgres_stores": (
        "store_id TEXT, client_id TEXT, region TEXT, store_manager_email TEXT"
    ),
    "raw_postgres_shelf_scans": (
        "scan_id TEXT, store_id TEXT, product_id TEXT, shelf_slot TEXT, facing_count INTEGER, "
        "expected_facings INTEGER, scanned_at TEXT, robot_unit_id TEXT"
    ),
    "raw_gcs_products": (
        "product_id TEXT, sku TEXT, product_name TEXT, category TEXT, supplier TEXT, active INTEGER"
    ),
    "raw_jira_issues": (
        "issue_key TEXT, store_id TEXT, category TEXT, status TEXT, opened_at TEXT, priority TEXT"
    ),
    "raw_web_events": (
        "event_id TEXT, client_id TEXT, store_id TEXT, event_type TEXT, occurred_at TEXT"
    ),
    "raw_inbound_planogram_feed": (
        "feed_batch_id TEXT, store_id TEXT, shelf_slot TEXT, product_id TEXT, "
        "expected_facings INTEGER, effective_from TEXT"
    ),
    "feed_registry": (
        "batch_id TEXT, feed_name TEXT, received_at TEXT, source_uri TEXT, row_count INTEGER, "
        "checksum_sha256 TEXT, status TEXT"
    ),
}

QUARANTINE_DDL = (
    "feed_batch_id TEXT, store_id TEXT, shelf_slot TEXT, product_id TEXT, "
    "expected_facings INTEGER, effective_from TEXT, reason TEXT"
)

RAW_COLUMNS = {
    "raw_postgres_stores": ["store_id", "client_id", "region", "store_manager_email"],
    "raw_postgres_shelf_scans": [
        "scan_id", "store_id", "product_id", "shelf_slot", "facing_count",
        "expected_facings", "scanned_at", "robot_unit_id",
    ],
    "raw_gcs_products": [
        "product_id", "sku", "product_name", "category", "supplier", "active",
    ],
    "raw_jira_issues": [
        "issue_key", "store_id", "category", "status", "opened_at", "priority",
    ],
    "raw_web_events": [
        "event_id", "client_id", "store_id", "event_type", "occurred_at",
    ],
    "raw_inbound_planogram_feed": [
        "feed_batch_id", "store_id", "shelf_slot", "product_id", "expected_facings",
        "effective_from",
    ],
    "feed_registry": [
        "batch_id", "feed_name", "received_at", "source_uri", "row_count",
        "checksum_sha256", "status",
    ],
}

SOURCES = [
    {"table": "raw_postgres_stores", "system": "Postgres (application DB)",
     "object": "public.stores", "load": "batch extract"},
    {"table": "raw_postgres_shelf_scans", "system": "Postgres (application DB)",
     "object": "public.shelf_scans", "load": "batch extract"},
    {"table": "raw_gcs_products", "system": "Google Cloud Storage",
     "object": "gs://retail-inbound/catalog/catalog-20261218-01.jsonl", "load": "batch load"},
    {"table": "raw_inbound_planogram_feed", "system": "Inbound client feed (GCS landing)",
     "object": "gs://retail-inbound/planograms/", "load": "batch load"},
    {"table": "raw_jira_issues", "system": "Jira",
     "object": "project OPS issues", "load": "API pull"},
    {"table": "raw_web_events", "system": "Web analytics",
     "object": "portal_events", "load": "daily export"},
]

STORES = [
    ("S-101", "client-a", "West", "dana.reyes@example.com"),
    ("S-102", "client-a", "West", "sam.oyelaran@example.com"),
    ("S-201", "client-b", "East", "priya.natarajan@example.com"),
    ("S-202", "client-b", "East", "lee.morgan@example.com"),
]

CLIENTS = {"client-a": "Cedar Markets", "client-b": "Harbor Foods"}

PRODUCTS = [
    ("P-001", "SKU-1001", "Sparkling Water 12pk", "beverages", "Bluepine Beverages", 1),
    ("P-002", "SKU-1002", "Sea Salt Chips", "snacks", "Crisp Harbor", 1),
    ("P-003", "SKU-1003", "Whole Milk 1L", "dairy", "Meadowline", 1),
    ("P-004", "SKU-1004", "Dish Soap 500ml", "household", "Clearwash", 1),
    ("P-005", "SKU-1005", "Baby Spinach 200g", "produce", "Greenrow", 1),
]

# (store_id, shelf_slot, product_id, expected_facings)
PLANOGRAM = [
    ("S-101", "A1", "P-001", 4), ("S-101", "A2", "P-002", 3), ("S-101", "A3", "P-003", 2),
    ("S-102", "A1", "P-001", 4), ("S-102", "A2", "P-004", 2), ("S-102", "A3", "P-005", 3),
    ("S-201", "A1", "P-002", 4), ("S-201", "A2", "P-003", 3), ("S-201", "A3", "P-004", 2),
    ("S-202", "A1", "P-001", 3), ("S-202", "A2", "P-005", 2), ("S-202", "A3", "P-002", 3),
]

SCAN_DATES = ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"]
ROBOT_UNITS = {"S-101": "U-01", "S-102": "U-02", "S-201": "U-03", "S-202": "U-04"}
SLOT_TIMES = {"A1": "06:00:00", "A2": "07:00:00", "A3": "08:00:00"}

# Six under-filled scans out of sixty: two empty slots and four below planogram.
NONCOMPLIANT = {
    ("S-101", "A2", "2026-12-17"): 1,
    ("S-101", "A3", "2026-12-18"): 0,
    ("S-102", "A1", "2026-12-16"): 2,
    ("S-201", "A3", "2026-12-15"): 0,
    ("S-201", "A1", "2026-12-18"): 3,
    ("S-202", "A2", "2026-12-17"): 1,
}

JIRA_ISSUES = [
    ("OPS-101", "S-101", "shelf_execution", "Open", "2026-12-17T09:10:00Z", "High"),
    ("OPS-102", "S-102", "planogram", "In Progress", "2026-12-16T14:00:00Z", "Medium"),
    ("OPS-103", "S-201", "data_feed", "Done", "2026-12-15T10:30:00Z", "High"),
    ("OPS-104", "S-202", "shelf_execution", "Open", "2026-12-17T16:45:00Z", "Medium"),
    ("OPS-105", "S-101", "catalog", "Done", "2026-12-14T08:00:00Z", "Low"),
    ("OPS-106", "S-201", "shelf_execution", "To Do", "2026-12-18T07:20:00Z", "High"),
]

WEB_EVENTS = [
    ("E-001", "client-a", "S-101", "report_viewed", "2026-12-15T10:00:00Z"),
    ("E-002", "client-a", "S-102", "report_viewed", "2026-12-16T11:20:00Z"),
    ("E-003", "client-b", "S-201", "report_viewed", "2026-12-16T15:05:00Z"),
    ("E-004", "client-b", "S-202", "extract_downloaded", "2026-12-17T09:40:00Z"),
    ("E-005", "client-a", "S-101", "report_viewed", "2026-12-17T13:30:00Z"),
    ("E-006", "client-b", "S-201", "report_viewed", "2026-12-18T08:15:00Z"),
    ("E-007", "client-a", "S-102", "extract_downloaded", "2026-12-18T09:50:00Z"),
    ("E-008", "client-b", "S-202", "report_viewed", "2026-12-18T10:10:00Z"),
]


def _checksum(rows: list[dict]) -> str:
    blob = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


def _planogram_rows(batch_id: str, effective_from: str) -> list[tuple]:
    return [
        (batch_id, store_id, shelf_slot, product_id, expected_facings, effective_from)
        for store_id, shelf_slot, product_id, expected_facings in PLANOGRAM
    ]


def _scan_rows() -> list[tuple]:
    out = []
    for date in SCAN_DATES:
        for store_id, shelf_slot, product_id, expected in PLANOGRAM:
            facing = NONCOMPLIANT.get((store_id, shelf_slot, date), expected)
            scanned_at = f"{date}T{SLOT_TIMES[shelf_slot]}Z"
            scan_id = f"SCN-{store_id.replace('-', '')}-{shelf_slot}-{date.replace('-', '')}"
            out.append((scan_id, store_id, product_id, shelf_slot, facing, expected,
                        scanned_at, ROBOT_UNITS[store_id]))
    return out


def fixture(drift: bool = False) -> dict:
    """Deterministic source batch. Drift adds one bad inbound planogram batch."""
    catalog_batch = "catalog-20261218-01"
    catalog_rows = [
        (product_id, sku, name, category, supplier, active)
        for product_id, sku, name, category, supplier, active in PRODUCTS
    ]
    catalog_checksum = _checksum([
        {"product_id": p[0], "sku": p[1], "product_name": p[2], "category": p[3],
         "supplier": p[4], "active": p[5]} for p in PRODUCTS
    ])

    planogram_rows: list[tuple] = []
    registry: list[tuple] = [(
        catalog_batch, "product_catalog", "2026-12-18T05:50:00Z",
        f"gs://retail-inbound/catalog/{catalog_batch}.jsonl", len(catalog_rows),
        catalog_checksum, "loaded",
    )]
    if drift:
        old_batch = "plano-20261218-01"
        old_rows = _planogram_rows(old_batch, "2026-12-18")
        planogram_rows.extend(old_rows)
        rows = _planogram_rows("plano-20261219-01", "2026-12-19")
        rows.extend([
            ("plano-20261219-01", "S-101", "A1", "P-999", 4, "2026-12-19"),
            ("plano-20261219-01", "S-102", "A2", "P-001", 2, "2026-12-19"),
            ("plano-20261219-01", "S-202", "A3", "P-002", -1, "2026-12-19"),
        ])
        planogram_rows.extend(rows)
        registry.append((
            old_batch, "planograms", "2026-12-18T06:05:00Z",
            f"gs://retail-inbound/planograms/2026-12-18/{old_batch}.jsonl", len(old_rows),
            _checksum([{"feed_batch_id": r[0], "store_id": r[1], "shelf_slot": r[2],
                        "product_id": r[3], "expected_facings": r[4], "effective_from": r[5]}
                       for r in old_rows]), "loaded",
        ))
        registry.append((
            "plano-20261219-01", "planograms", "2026-12-19T06:05:00Z",
            "gs://retail-inbound/planograms/2026-12-19/plano-20261219-01.jsonl", len(rows),
            _checksum([{"feed_batch_id": r[0], "store_id": r[1], "shelf_slot": r[2],
                        "product_id": r[3], "expected_facings": r[4], "effective_from": r[5]}
                       for r in rows]), "loaded",
        ))
    else:
        batch = "plano-20261218-01"
        rows = _planogram_rows(batch, "2026-12-18")
        planogram_rows.extend(rows)
        registry.append((
            batch, "planograms", "2026-12-18T06:05:00Z",
            f"gs://retail-inbound/planograms/2026-12-18/{batch}.jsonl", len(rows),
            _checksum([{"feed_batch_id": r[0], "store_id": r[1], "shelf_slot": r[2],
                        "product_id": r[3], "expected_facings": r[4], "effective_from": r[5]}
                       for r in rows]), "loaded",
        ))
    return {
        "raw_postgres_stores": list(STORES),
        "raw_postgres_shelf_scans": _scan_rows(),
        "raw_gcs_products": catalog_rows,
        "raw_inbound_planogram_feed": planogram_rows,
        "raw_jira_issues": list(JIRA_ISSUES),
        "raw_web_events": list(WEB_EVENTS),
        "feed_registry": registry,
    }


# --- dbt-style models -------------------------------------------------------

MODELS = [
    {"name": "stg_stores", "layer": "staging", "version": "1.0.0",
     "depends_on": ["raw_postgres_stores"],
     "description": "Trim and normalise application-database store records.",
     "sql": "SELECT store_id, client_id, region, LOWER(TRIM(store_manager_email)) "
            "AS store_manager_email FROM raw_postgres_stores"},
    {"name": "stg_shelf_scans", "layer": "staging", "version": "1.0.0",
     "depends_on": ["raw_postgres_shelf_scans"],
     "description": "Typed shelf scans with a scan_date partition and scan_id dedupe.",
     "sql": "SELECT scan_id, store_id, product_id, shelf_slot, "
            "CAST(facing_count AS INTEGER) AS facing_count, "
            "CAST(expected_facings AS INTEGER) AS expected_facings, scanned_at, "
            "SUBSTR(scanned_at, 1, 10) AS scan_date, robot_unit_id FROM ("
            "SELECT *, ROW_NUMBER() OVER (PARTITION BY scan_id ORDER BY scanned_at DESC) AS _rn "
            "FROM raw_postgres_shelf_scans) WHERE _rn = 1"},
    {"name": "stg_products", "layer": "staging", "version": "1.0.0",
     "depends_on": ["raw_gcs_products"],
     "description": "Active product catalog rows from object storage with normalised category.",
     "sql": "SELECT product_id, sku, TRIM(product_name) AS product_name, "
            "LOWER(TRIM(category)) AS category, supplier, active FROM raw_gcs_products "
            "WHERE active = 1"},
    {"name": "stg_planograms", "layer": "staging", "version": "1.0.0",
     "depends_on": ["raw_inbound_planogram_feed"],
     "description": "Latest effective inbound planogram batch.",
     "sql": "SELECT feed_batch_id, store_id, shelf_slot, product_id, "
            "CAST(expected_facings AS INTEGER) AS expected_facings, effective_from, "
            "SUBSTR(effective_from, 1, 10) AS effective_date FROM raw_inbound_planogram_feed "
            "WHERE feed_batch_id = (SELECT feed_batch_id FROM raw_inbound_planogram_feed "
            "ORDER BY effective_from DESC, feed_batch_id DESC LIMIT 1)"},
    {"name": "stg_jira_issues", "layer": "staging", "version": "1.0.0",
     "depends_on": ["raw_jira_issues"],
     "description": "Operations issues pulled from Jira with normalised category and status.",
     "sql": "SELECT issue_key, store_id, LOWER(TRIM(category)) AS category, "
            "TRIM(status) AS status, opened_at, priority FROM raw_jira_issues"},
    {"name": "stg_web_events", "layer": "staging", "version": "1.0.0",
     "depends_on": ["raw_web_events"],
     "description": "Client portal web-analytics events with an event_date partition.",
     "sql": "SELECT event_id, client_id, store_id, LOWER(TRIM(event_type)) AS event_type, "
            "occurred_at, SUBSTR(occurred_at, 1, 10) AS event_date FROM raw_web_events"},
    {"name": "dim_product", "layer": "intermediate", "version": "1.0.0",
     "depends_on": ["stg_products"],
     "description": "Conformed product dimension for BI tools and AI marts.",
     "sql": "SELECT product_id, sku, product_name, category, supplier FROM stg_products"},
    {"name": "fct_shelf_scans", "layer": "intermediate", "version": "1.0.0",
     "depends_on": ["stg_shelf_scans", "stg_stores", "dim_product"],
     "description": "Shelf scan fact table with compliance and out-of-stock flags, "
                    "partitioned by scan_date.",
     "sql": "SELECT s.scan_id, s.store_id, st.client_id, s.product_id, p.category, "
            "p.product_name, s.scan_date, s.shelf_slot, s.facing_count, s.expected_facings, "
            "CASE WHEN s.facing_count >= s.expected_facings THEN 1 ELSE 0 END AS is_compliant, "
            "CASE WHEN s.facing_count = 0 THEN 1 ELSE 0 END AS is_out_of_stock, "
            "s.robot_unit_id FROM stg_shelf_scans s "
            "JOIN stg_stores st ON st.store_id = s.store_id "
            "LEFT JOIN dim_product p ON p.product_id = s.product_id"},
    {"name": "mart_planogram_compliance", "layer": "mart", "version": "1.0.0",
     "depends_on": ["fct_shelf_scans"],
     "description": "Daily planogram compliance mart by store for BI dashboards, "
                    "partitioned by scan_date.",
     "sql": "SELECT store_id, client_id, scan_date, COUNT(*) AS scan_count, "
            "SUM(is_compliant) AS compliant_scans, "
            "ROUND(100.0 * SUM(is_compliant) / COUNT(*), 1) AS compliance_rate_pct, "
            "SUM(is_out_of_stock) AS out_of_stock_scans FROM fct_shelf_scans "
            "GROUP BY store_id, client_id, scan_date"},
    {"name": "mart_client_reporting", "layer": "mart", "version": "1.0.0",
     "depends_on": ["fct_shelf_scans", "stg_stores", "stg_jira_issues", "raw_web_events"],
     "description": "Client reporting mart for outbound extracts and data sharing, "
                    "partitioned by client_id.",
     "sql": "SELECT f.client_id, f.store_id, st.region, COUNT(*) AS scan_count, "
            "ROUND(100.0 * SUM(f.is_compliant) / COUNT(*), 1) AS compliance_rate_pct, "
            "SUM(f.is_out_of_stock) AS out_of_stock_scans, "
            "(SELECT COUNT(*) FROM stg_jira_issues j WHERE j.store_id = f.store_id "
            "AND j.status <> 'Done') AS open_issues, "
            "(SELECT COUNT(*) FROM raw_web_events e WHERE e.store_id = f.store_id "
            "AND e.event_type = 'report_viewed') AS report_views "
            "FROM fct_shelf_scans f JOIN stg_stores st ON st.store_id = f.store_id "
            "GROUP BY f.client_id, f.store_id, st.region"},
    {"name": "mart_ops_directory", "layer": "mart", "version": "1.0.0",
     "depends_on": ["stg_stores"],
     "description": "Store contact directory for operations, partitioned by client_id, "
                    "with a PII-tagged manager_email column.",
     "sql": "SELECT store_id, client_id, region, store_manager_email AS manager_email "
            "FROM stg_stores"},
]

MART_TABLES = ["mart_planogram_compliance", "mart_client_reporting", "mart_ops_directory"]
STAGING_TABLES = [m["name"] for m in MODELS if m["layer"] == "staging"]
INTERMEDIATE_TABLES = [m["name"] for m in MODELS if m["layer"] == "intermediate"]

# Simulated warehouse storage stats, used by the cost estimator (bytes per table).
STORAGE_BYTES = {
    "raw_postgres_stores": 2_000_000,
    "raw_postgres_shelf_scans": 900_000_000,
    "raw_gcs_products": 1_000_000,
    "raw_inbound_planogram_feed": 1_000_000,
    "raw_jira_issues": 1_000_000,
    "raw_web_events": 2_000_000,
    "stg_stores": 2_000_000,
    "stg_shelf_scans": 600_000_000,
    "stg_products": 1_000_000,
    "stg_planograms": 1_000_000,
    "stg_jira_issues": 1_000_000,
    "stg_web_events": 2_000_000,
    "dim_product": 1_000_000,
    "fct_shelf_scans": 900_000_000,
    "mart_planogram_compliance": 240_000_000,
    "mart_client_reporting": 120_000_000,
    "mart_ops_directory": 40_000_000,
}

PARTITIONS = {
    "fct_shelf_scans": {"column": "scan_date", "count": 30, "unit": "daily partitions"},
    "mart_planogram_compliance": {"column": "scan_date", "count": 30, "unit": "daily partitions"},
    "mart_client_reporting": {"column": "client_id", "count": 2, "unit": "client partitions"},
    "mart_ops_directory": {"column": "client_id", "count": 2, "unit": "client partitions"},
}

TIB = 1024 ** 4
RATE_USD_PER_TIB = 6.25
PER_QUERY_CAP_BYTES = 250_000_000
MONTHLY_BUDGET_USD = 25.0
MODEL_BUILDS_PER_DAY = 4

# --- dbt-style schema tests -------------------------------------------------

TESTS = [
    {"id": "T01", "kind": "not_null", "model": "stg_products",
     "target": "product_id", "description": "product_id is never null",
     "sql": "SELECT COUNT(*) FROM stg_products WHERE product_id IS NULL"},
    {"id": "T02", "kind": "unique", "model": "stg_products",
     "target": "product_id", "description": "product_id is unique",
     "sql": "SELECT COUNT(*) FROM (SELECT product_id FROM stg_products "
            "GROUP BY product_id HAVING COUNT(*) > 1)"},
    {"id": "T03", "kind": "accepted_values", "model": "stg_products",
     "target": "category", "description": "category is a known product category",
     "sql": "SELECT COUNT(*) FROM stg_products WHERE category NOT IN "
            "('beverages', 'snacks', 'dairy', 'household', 'produce')"},
    {"id": "T04", "kind": "not_null", "model": "stg_shelf_scans",
     "target": "scan_id", "description": "scan_id is never null",
     "sql": "SELECT COUNT(*) FROM stg_shelf_scans WHERE scan_id IS NULL"},
    {"id": "T05", "kind": "unique", "model": "stg_shelf_scans",
     "target": "scan_id", "description": "scan_id is unique after staging dedupe",
     "sql": "SELECT COUNT(*) FROM (SELECT scan_id FROM stg_shelf_scans "
            "GROUP BY scan_id HAVING COUNT(*) > 1)"},
    {"id": "T06", "kind": "relationships", "model": "fct_shelf_scans",
     "target": "product_id -> dim_product.product_id",
     "description": "every shelf scan product exists in the product dimension",
     "sql": "SELECT COUNT(*) FROM fct_shelf_scans f WHERE NOT EXISTS "
            "(SELECT 1 FROM dim_product d WHERE d.product_id = f.product_id)"},
    {"id": "T07", "kind": "relationships", "model": "fct_shelf_scans",
     "target": "store_id -> stg_stores.store_id",
     "description": "every shelf scan store exists in the store staging model",
     "sql": "SELECT COUNT(*) FROM fct_shelf_scans f WHERE NOT EXISTS "
            "(SELECT 1 FROM stg_stores s WHERE s.store_id = f.store_id)"},
    {"id": "T08", "kind": "relationships", "model": "stg_planograms",
     "target": "product_id -> dim_product.product_id",
     "description": "every planogram product exists in the product catalog",
     "sql": "SELECT COUNT(*) FROM stg_planograms p WHERE NOT EXISTS "
            "(SELECT 1 FROM dim_product d WHERE d.product_id = p.product_id)"},
    {"id": "T09", "kind": "unique_combination", "model": "stg_planograms",
     "target": "store_id, shelf_slot",
     "description": "a store shelf slot appears once in the latest planogram batch",
     "sql": "SELECT COUNT(*) FROM (SELECT store_id, shelf_slot FROM stg_planograms "
            "GROUP BY store_id, shelf_slot HAVING COUNT(*) > 1)"},
    {"id": "T10", "kind": "accepted_range", "model": "stg_planograms",
     "target": "expected_facings >= 1",
     "description": "expected facings is at least one",
     "sql": "SELECT COUNT(*) FROM stg_planograms WHERE expected_facings < 1"},
    {"id": "T11", "kind": "accepted_range", "model": "mart_planogram_compliance",
     "target": "compliance_rate_pct between 0 and 100",
     "description": "compliance rate stays within 0 to 100 percent",
     "sql": "SELECT COUNT(*) FROM mart_planogram_compliance "
            "WHERE compliance_rate_pct < 0 OR compliance_rate_pct > 100"},
    {"id": "T12", "kind": "source_freshness", "model": "feed_registry",
     "target": "received_at >= 2026-12-17",
     "description": "every registered feed batch arrived within the freshness window",
     "sql": "SELECT COUNT(*) FROM feed_registry WHERE received_at < '2026-12-17T00:00:00Z'"},
    {"id": "T13", "kind": "feed_integrity", "model": "feed_registry",
     "target": "checksum_sha256 present",
     "description": "every feed batch carries a content checksum",
     "sql": "SELECT COUNT(*) FROM feed_registry WHERE checksum_sha256 IS NULL "
            "OR LENGTH(checksum_sha256) <> 64"},
]

# --- access policy ----------------------------------------------------------

ROLES = {
    "data_engineer": {
        "allowed": set(RAW_DDL) | set(STAGING_TABLES) | set(INTERMEDIATE_TABLES) | set(MART_TABLES),
        "mask_pii": True, "client_scope": None,
    },
    "analytics_engineer": {
        "allowed": set(STAGING_TABLES) | set(INTERMEDIATE_TABLES) | set(MART_TABLES),
        "mask_pii": True, "client_scope": None,
    },
    "bi_analyst": {
        "allowed": set(MART_TABLES), "mask_pii": True, "client_scope": None,
    },
    "client_reader": {
        "allowed": {"mart_client_reporting"}, "mask_pii": True, "client_scope": "client-a",
    },
}

PII_COLUMNS = {
    "stg_stores": ["store_manager_email"],
    "mart_ops_directory": ["manager_email"],
}

ACCESS_BAD = {
    "bi_analyst": {"mask_pii": False},
    "client_reader": {"allowed_add": ["raw_postgres_stores"], "client_scope": None},
}

ACCESS_CHECKS = [
    {"role": "bi_analyst", "table": "mart_ops_directory"},
    {"role": "client_reader", "table": "mart_client_reporting"},
    {"role": "client_reader", "table": "raw_postgres_shelf_scans"},
    {"role": "bi_analyst", "table": "mart_client_reporting"},
]

PRIVILEGED_RAW_TABLES = set(RAW_DDL) | set(STAGING_TABLES) | set(INTERMEDIATE_TABLES)


def policy_findings(roles: dict) -> list[dict]:
    out: list[dict] = []
    for role, cfg in roles.items():
        allowed = cfg.get("allowed", set())
        if not cfg.get("mask_pii", True) and any(PII_COLUMNS.get(t) for t in allowed):
            out.append({"code": "pii_unmasked",
                        "detail": f"{role} can read PII columns without the masking policy"})
    reader = roles.get("client_reader", {})
    if not reader.get("client_scope"):
        out.append({"code": "client_no_row_filter",
                    "detail": "client_reader has no client row filter on the reporting mart"})
    for role in ("bi_analyst", "client_reader"):
        cfg = roles.get(role, {})
        exposed = sorted(t for t in cfg.get("allowed", set()) if t in PRIVILEGED_RAW_TABLES)
        if exposed:
            out.append({"code": "broad_table_access",
                        "detail": f"{role} is granted raw, staging or intermediate tables: "
                                  f"{', '.join(exposed)}"})
    return out


def clean_roles() -> dict:
    return {
        role: {"allowed": set(cfg["allowed"]), "mask_pii": cfg["mask_pii"],
               "client_scope": cfg["client_scope"]}
        for role, cfg in ROLES.items()
    }


def roles_with_overrides(overrides: dict) -> dict:
    roles = clean_roles()
    for role, patch in overrides.items():
        cfg = roles[role]
        if "mask_pii" in patch:
            cfg["mask_pii"] = patch["mask_pii"]
        if "client_scope" in patch:
            cfg["client_scope"] = patch["client_scope"]
        if "allowed_add" in patch:
            cfg["allowed"] |= set(patch["allowed_add"])
    return roles


# --- cost guard queries -----------------------------------------------------

QUERIES = [
    {"id": "Q-01", "title": "Daily planogram compliance by store",
     "table": "mart_planogram_compliance",
     "sql": "SELECT store_id, scan_date, compliance_rate_pct FROM mart_planogram_compliance "
            "WHERE scan_date >= '2026-12-12' ORDER BY scan_date DESC, store_id",
     "partition_filter": "scan_date >= '2026-12-12' (7 of 30 daily partitions)",
     "scan_fraction": 7 / 30, "runs_per_day": 200},
    {"id": "Q-02", "title": "Client reporting extract refresh",
     "table": "mart_client_reporting",
     "sql": "SELECT client_id, store_id, compliance_rate_pct FROM mart_client_reporting "
            "WHERE client_id = 'client-a'",
     "partition_filter": "client_id = 'client-a' (1 of 2 client partitions)",
     "scan_fraction": 1 / 2, "runs_per_day": 50},
    {"id": "Q-03", "title": "Shelf scan drilldown (7 days)",
     "table": "fct_shelf_scans",
     "sql": "SELECT scan_date, store_id, product_id, facing_count FROM fct_shelf_scans "
            "WHERE scan_date >= '2026-12-12'",
     "partition_filter": "scan_date >= '2026-12-12' (7 of 30 daily partitions)",
     "scan_fraction": 7 / 30, "runs_per_day": 100},
]

RUNAWAY_QUERY = {
    "id": "Q-04", "title": "Ad-hoc full scan export",
    "table": "fct_shelf_scans",
    "sql": "SELECT scan_date, store_id, product_id, facing_count FROM fct_shelf_scans "
           "ORDER BY scan_date DESC",
    "partition_filter": None,
    "scan_fraction": 1.0, "runs_per_day": 200,
    "suggested_filter": "scan_date >= '2026-12-15' (7 of 30 daily partitions)",
    "suggested_fraction": 7 / 30,
}

# --- governed metrics -------------------------------------------------------

METRICS = [
    {"id": "planogram_compliance_rate", "name": "Planogram compliance rate",
     "definition": "Percent of shelf scans where facing count met or exceeded the "
                   "planogram requirement.",
     "unit": "%", "source": "fct_shelf_scans", "owner": "analytics-engineering",
     "version": "v1", "target": ">= 90%",
     "sql": "SELECT ROUND(100.0 * SUM(is_compliant) / COUNT(*), 1) AS value "
            "FROM fct_shelf_scans"},
    {"id": "out_of_stock_scan_rate", "name": "Out-of-stock scan rate",
     "definition": "Percent of shelf scans that recorded zero facings for the slot.",
     "unit": "%", "source": "fct_shelf_scans", "owner": "analytics-engineering",
     "version": "v1",
     "sql": "SELECT ROUND(100.0 * SUM(is_out_of_stock) / COUNT(*), 1) AS value "
            "FROM fct_shelf_scans"},
    {"id": "open_ops_issues", "name": "Open ops issues",
     "definition": "Count of Jira operations issues whose status is not Done.",
     "unit": "issues", "source": "stg_jira_issues", "owner": "operations-analytics",
     "version": "v1",
     "sql": "SELECT COUNT(*) AS value FROM stg_jira_issues WHERE status <> 'Done'"},
    {"id": "portal_report_views", "name": "Client portal report views",
     "definition": "Count of client portal report_viewed events across all clients.",
     "unit": "views", "source": "raw_web_events", "owner": "customer-analytics",
     "version": "v1",
     "sql": "SELECT COUNT(*) AS value FROM raw_web_events WHERE event_type = 'report_viewed'"},
    {"id": "active_robot_units", "name": "Active robot units",
     "definition": "Distinct shelf-scanning robot units that reported at least one scan.",
     "unit": "units", "source": "stg_shelf_scans", "owner": "fleet-analytics",
     "version": "v1",
     "sql": "SELECT COUNT(DISTINCT robot_unit_id) AS value FROM stg_shelf_scans"},
]

EXPECTED_METRICS = {
    "planogram_compliance_rate": 90.0,
    "out_of_stock_scan_rate": 3.3,
    "open_ops_issues": 4.0,
    "portal_report_views": 6.0,
    "active_robot_units": 4.0,
}

METRIC_KEYWORDS = {
    "planogram_compliance_rate": ["compliance", "planogram"],
    "out_of_stock_scan_rate": ["out of stock", "out-of-stock", "out_of_stock"],
    "open_ops_issues": ["ops issue", "ops issues", "jira", "still open", "open issue",
                        "open issues", "issues"],
    "portal_report_views": ["report view", "report views", "portal", "download"],
    "active_robot_units": ["robot", "units", "fleet"],
}

EXPECTED_QUESTIONS = [
    ("What is our planogram compliance rate?", "planogram_compliance_rate"),
    ("How many ops issues are still open?", "open_ops_issues"),
    ("How many client report views were logged on the portal?", "portal_report_views"),
    ("How many robot units are active?", "active_robot_units"),
    ("What share of scans were out of stock?", "out_of_stock_scan_rate"),
]

SYSTEM = (
    "You are the BI assistant for a retail shelf-analytics warehouse. Choose the one governed "
    "metric that answers the question.\n"
    "Answer in exactly two lines:\n"
    "METRIC: <metric id from the list>\n"
    "NOTE: one plain sentence for the business reader."
)

# --- scenarios --------------------------------------------------------------

SCENARIOS = [
    {"id": "clean", "title": "Clean daily run",
     "why": "All sources land, dbt-style models build, every data-quality test passes, the "
            "client extract ships with lineage, access checks pass and query cost stays in budget.",
     "drift": False, "policy_overrides": {}, "extra_queries": [],
     "question": "What is our planogram compliance rate?",
     "expect": {"tests_failed_before": 0, "quarantined": 0, "policy_findings_before": 0,
                "blocked_queries": 0}},
    {"id": "feed-drift", "title": "Planogram feed drift",
     "why": "An inbound planogram batch carries an unknown product, a duplicate store slot and "
            "a negative facing count. Three tests fail; the bad rows are quarantined and the "
            "rerun passes.",
     "drift": True, "policy_overrides": {}, "extra_queries": [],
     "question": "How many client report views were logged on the portal?",
     "expect": {"tests_failed_before": 3, "quarantined": 3, "policy_findings_before": 0,
                "blocked_queries": 0}},
    {"id": "access-regression", "title": "Access policy regression",
     "why": "A policy change unmasked PII for analysts, opened a raw table to client readers "
            "and dropped the reader row filter. Governance checks catch all three and the "
            "applied fix restores least privilege.",
     "drift": False, "policy_overrides": ACCESS_BAD, "extra_queries": [],
     "question": "How many ops issues are still open?",
     "expect": {"tests_failed_before": 0, "quarantined": 0, "policy_findings_before": 3,
                "blocked_queries": 0}},
    {"id": "cost-runaway", "title": "Runaway dashboard query",
     "why": "A new export scans the full scan table with no partition filter. The cost guard "
            "blocks it, shows the partition-filter rewrite and projects spend back under budget.",
     "drift": False, "policy_overrides": {}, "extra_queries": [RUNAWAY_QUERY],
     "question": "How many robot units are active?",
     "expect": {"tests_failed_before": 0, "quarantined": 0, "policy_findings_before": 0,
                "blocked_queries": 1}},
]
