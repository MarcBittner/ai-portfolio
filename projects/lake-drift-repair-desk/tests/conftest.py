import duckdb
import pytest
from hcl import BEDS_TF

from lakedesk import sample
from lakedesk.lake import Table

RUNS = ["2027-03-02-06", "2027-03-02-12", "2027-03-02-18"]


@pytest.fixture(scope="session")
def lake(tmp_path_factory):
    root = tmp_path_factory.mktemp("lake")
    sample.build(root)
    return root


@pytest.fixture
def tiny(tmp_path):
    """Three sites, three runs. The caller gives the columns and rows of the last run, in two files."""
    def make(columns, first, second, old=None):
        con = duckdb.connect()
        src = tmp_path / "src"
        for run in RUNS[:2]:
            sample.write_parquet(con, src / f"run={run}/part-0.parquet", [("site", "string"), ("open", "int")],
                                 old or [("A", 10), ("B", 4), ("C", 20)])
        sample.write_parquet(con, src / f"run={RUNS[2]}/part-0.parquet", columns, first)
        sample.write_parquet(con, src / f"run={RUNS[2]}/part-1.parquet", columns, second)
        sample.write_parquet(con, tmp_path / "gov.parquet", [("site", "string"), ("open", "int")], [("G", 7)])
        (src / "table.tf").write_text(BEDS_TF)
        return Table.create(tmp_path / "work", src, tmp_path / "gov.parquet",
                            {"Total open": "SELECT SUM(open) AS total FROM beds WHERE run = (SELECT MAX(run) FROM beds)",
                             "Sites": "SELECT COUNT(site) AS sites FROM beds"})
    return make


@pytest.fixture
def renamed(tiny):
    # "open" became two columns. By hand: open_a is 11 + 5 + 19 = 35, and every value sits near 10, 4 and 20.
    return tiny([("site", "string"), ("open_a", "int"), ("open_b", "int")], [("A", 11, 30), ("B", 5, 40)], [("C", 19, 60)])
