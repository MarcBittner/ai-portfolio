"""Loads the invented raw tables into a DuckDB file so dbt can build on it: python -m practice360.seed file [load]."""
import sys

import duckdb

from .warehouse import load_raw

if __name__ == "__main__":
    with duckdb.connect(sys.argv[1]) as con:
        load_raw(con, sys.argv[2] if len(sys.argv) > 2 else "clean")
