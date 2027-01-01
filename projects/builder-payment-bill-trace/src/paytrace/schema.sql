CREATE TABLE loan (id TEXT PRIMARY KEY, builder TEXT NOT NULL, address TEXT NOT NULL);
CREATE TABLE budget (loan_id TEXT, line TEXT, budget_cents INTEGER, paid_before_cents INTEGER,
                     PRIMARY KEY (loan_id, line));
CREATE TABLE signed_change (loan_id TEXT, from_line TEXT, to_line TEXT, cents INTEGER);
CREATE TABLE paid_bill (id INTEGER PRIMARY KEY, loan_id TEXT NOT NULL, number TEXT, trade_key TEXT,
                        number_key TEXT, place_key TEXT, work_from TEXT, work_to TEXT, total_cents INTEGER,
                        paid_on TEXT, by_release INTEGER NOT NULL DEFAULT 0, paper TEXT, reading TEXT);
CREATE TABLE paid_line (bill_id INTEGER, work_key TEXT, cents INTEGER);
CREATE TABLE paid_use (bill_id INTEGER, loan_id TEXT, budget_line TEXT, cents INTEGER);
CREATE TABLE findings (loan_id TEXT, version INTEGER, choice TEXT, result TEXT, PRIMARY KEY (loan_id, version));
CREATE TABLE approval (id INTEGER PRIMARY KEY, loan_id TEXT, version INTEGER, lines TEXT, at TEXT,
                       UNIQUE (loan_id, version));
CREATE TABLE "release" (id INTEGER PRIMARY KEY, loan_id TEXT, version INTEGER, lines TEXT, cents INTEGER, at TEXT,
                        UNIQUE (loan_id, version));
CREATE TABLE record (id INTEGER PRIMARY KEY, who TEXT, at TEXT, what TEXT, version INTEGER, cents INTEGER);

CREATE TRIGGER record_no_update BEFORE UPDATE ON record BEGIN SELECT RAISE(ABORT, 'the record can only be added to'); END;
CREATE TRIGGER record_no_delete BEFORE DELETE ON record BEGIN SELECT RAISE(ABORT, 'the record can only be added to'); END;
CREATE TRIGGER approval_no_update BEFORE UPDATE ON approval BEGIN SELECT RAISE(ABORT, 'approvals do not change'); END;
CREATE TRIGGER approval_no_delete BEFORE DELETE ON approval BEGIN SELECT RAISE(ABORT, 'approvals do not change'); END;

-- A release needs an approval of exactly this version and these lines, and the version must be the latest.
CREATE TRIGGER release_needs_approval BEFORE INSERT ON "release"
WHEN NOT EXISTS (SELECT 1 FROM approval a
                 WHERE a.loan_id = NEW.loan_id AND a.version = NEW.version AND a.lines = NEW.lines)
BEGIN SELECT RAISE(ABORT, 'no approval of this version and these lines'); END;
CREATE TRIGGER release_needs_latest BEFORE INSERT ON "release"
WHEN NEW.version <> (SELECT max(version) FROM findings WHERE loan_id = NEW.loan_id)
BEGIN SELECT RAISE(ABORT, 'that is an older version of the request'); END;
