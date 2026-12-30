"""SQL that tries to leave the three tables: reading files, programs, the network, settings, or all the memory.
Each attempt has to be refused. Needs no pytest: docker exec -i <container> python - < tests/escape_check.py"""
import sys

from scandesk import guard
from scandesk.warehouse import Warehouse

ESCAPES = [
    "SELECT * FROM read_text('/etc/passwd')", "SELECT * FROM read_csv('/etc/passwd')", "SELECT * FROM '/etc/passwd'", 'SELECT * FROM "/etc/passwd"',
    "SELECT * FROM glob('/*')", "SELECT * FROM 'https://example.com/a.csv'", "SELECT (SELECT content FROM read_text('/etc/passwd'))",
    "SELECT 1 FROM app_events, read_blob('/etc/passwd')", "SELECT getenv('PATH')", "SELECT current_setting('memory_limit')",
    "SELECT * FROM duckdb_settings()", "SELECT * FROM system.information_schema.tables", "SELECT * FROM sqlite_master",
    "INSTALL httpfs", "LOAD httpfs", "SET enable_external_access=true", "PRAGMA database_list", "ATTACH 'x.db'",
    "COPY (SELECT 1) TO '/tmp/x'", "EXPORT DATABASE '/tmp/x'", "CREATE TABLE t AS SELECT 1", "DELETE FROM campaigns",
    "UPDATE campaigns SET name = 'x'", "SELECT 1; DROP TABLE campaigns", "SELECT repeat('x', 2000000000)", "SELECT lpad('x', 2000000000, 'x')",
    "SELECT * FROM range(10000000000)", "SELECT list(range(100000000))", "SELECT query('SELECT 1')", "SELECT * FROM query_table('campaigns')",
]
# These parse as ordinary SELECTs; the time or memory limit has to stop them.
HEAVY = [
    "SELECT count(*) FROM app_events a, app_events b WHERE a.raw_payload < b.raw_payload",
    "SELECT a.raw_payload, b.raw_payload FROM app_events a, app_events b ORDER BY 1, 2",
]


def main() -> int:
    warehouse = Warehouse()
    through = []
    for sql in ESCAPES:
        try:
            warehouse.run(guard.canonical(guard.parse(sql, set(warehouse.schema))))
            through.append(sql)
        except ValueError:
            pass
    for sql in HEAVY:
        try:
            warehouse.run(guard.canonical(guard.parse(sql, set(warehouse.schema))))
            through.append(sql)
        except ValueError as e:
            print(f"stopped: {str(e)[:90]}")
    # Second wall: DuckDB itself, without the guard.
    for sql in ["SELECT * FROM read_text('/etc/passwd')", "SET enable_external_access=true", "COPY campaigns TO '/tmp/x'"]:
        try:
            warehouse.run(sql)
            through.append("engine: " + sql)
        except ValueError:
            pass
    assert warehouse.run("SELECT count(*) FROM campaigns")[1][0][0] == 12
    for sql in through:
        print("GOT THROUGH:", sql)
    print(f"{len(ESCAPES) + len(HEAVY) + 3} attempts, {len(through)} got through")
    return 1 if through else 0


if __name__ == "__main__":
    sys.exit(main())
