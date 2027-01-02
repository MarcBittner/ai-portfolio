CREATE TABLE trial (kind INTEGER, week INTEGER, outcome TEXT CHECK (outcome IN ('right', 'wrong', 'passed')));
CREATE TABLE assumption (kind INTEGER PRIMARY KEY, hand_minutes REAL, check_minutes REAL);
-- Who checks each kind, for one request only.
CREATE TABLE choice (kind INTEGER PRIMARY KEY, checked REAL);
