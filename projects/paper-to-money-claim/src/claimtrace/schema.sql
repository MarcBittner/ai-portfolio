-- Written so that PostgreSQL takes it unchanged.
CREATE TABLE IF NOT EXISTS fact_change (
    visitor    TEXT    NOT NULL,
    case_id    TEXT    NOT NULL,
    seq        INTEGER NOT NULL,
    field      TEXT    NOT NULL,
    old_value  TEXT,
    new_value  TEXT    NOT NULL,
    action     TEXT    NOT NULL CHECK (action IN ('confirmed', 'changed')),
    changed_by TEXT    NOT NULL,
    changed_at TEXT    NOT NULL,
    PRIMARY KEY (visitor, case_id, seq)
);
