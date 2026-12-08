"""A fictional advocacy supporter database, with the two schema habits that bite on a managed MySQL."""

from __future__ import annotations

SUPPORTERS = 3000

SCHEMA = [
    "CREATE DATABASE supporters",
    "CREATE TABLE supporters.supporter (id INT PRIMARY KEY AUTO_INCREMENT, email VARCHAR(80) NOT NULL UNIQUE,"
    " subscribed TINYINT NOT NULL DEFAULT 1) ENGINE=InnoDB",
    "CREATE TABLE supporters.signature (id INT PRIMARY KEY AUTO_INCREMENT, supporter_id INT NOT NULL,"
    " petition VARCHAR(40) NOT NULL, client_ref CHAR(12) NOT NULL UNIQUE) ENGINE=InnoDB",
    "CREATE TABLE supporters.mailing_open (supporter_id INT NOT NULL, mailing VARCHAR(40) NOT NULL) ENGINE=InnoDB",
    "CREATE TABLE supporters.legacy_zip (zip CHAR(5) PRIMARY KEY, district VARCHAR(12) NOT NULL) ENGINE=MyISAM",
]


def seed_statements() -> list[str]:
    people = ",".join(f"('supporter{i}@example.org',1)" for i in range(1, SUPPORTERS + 1))
    opens = ",".join(f"({1 + i % SUPPORTERS},'river-cleanup-{i % 3}')" for i in range(2000))
    zips = ",".join(f"('{10000 + i}','D-{i % 12}')" for i in range(500))
    return [*SCHEMA,
            f"INSERT INTO supporters.supporter (email, subscribed) VALUES {people}",
            f"INSERT INTO supporters.mailing_open VALUES {opens}",
            f"INSERT INTO supporters.legacy_zip VALUES {zips}"]


PREFLIGHT = [
    ("Tables that are not InnoDB (not covered by a consistent snapshot)",
     "SELECT table_name FROM information_schema.tables WHERE table_schema='supporters' AND engine<>'InnoDB'"),
    ("Tables without a primary key (row-based replication scans the whole table per changed row)",
     "SELECT t.table_name FROM information_schema.tables t LEFT JOIN information_schema.table_constraints c"
     " ON c.table_schema=t.table_schema AND c.table_name=t.table_name AND c.constraint_type='PRIMARY KEY'"
     " WHERE t.table_schema='supporters' AND c.constraint_name IS NULL"),
]
