import sqlite3
from importlib import resources

from . import survey


def connect(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init(path: str) -> None:
    con = connect(path)
    with con:
        con.executescript(resources.files(__package__).joinpath("schema.sql").read_text())
        if con.execute("SELECT COUNT(*) FROM respondents").fetchone()[0] == 0:
            con.executemany(
                "INSERT INTO respondents VALUES (:id, :age_group, :gender, :region, :education, :heard, :would_enroll)",
                survey.sample())
            con.executemany(
                "INSERT INTO targets VALUES (?, ?, ?)",
                [(v, level, pop) for v, spec in survey.VARIABLES.items() for level, (pop, _) in spec["levels"].items()])
    con.close()
