CREATE TABLE officeholders (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, office TEXT NOT NULL, district TEXT NOT NULL,
    term_start TEXT NOT NULL, term_end TEXT NOT NULL
);
CREATE TABLE aliases (district TEXT, name_key TEXT, officeholder_id INTEGER, PRIMARY KEY (district, name_key));
CREATE TABLE totals (bill TEXT PRIMARY KEY, title TEXT, vote_date TEXT, yes INTEGER, no INTEGER);
CREATE TABLE vote_rows (
    id INTEGER PRIMARY KEY, source TEXT, bill TEXT, vote_date TEXT, district TEXT, raw_name TEXT, vote TEXT,
    officeholder_id INTEGER, dropped INTEGER NOT NULL DEFAULT 0,
    UNIQUE (source, bill, district, raw_name)
);
CREATE TABLE rulings (bill TEXT, officeholder_id INTEGER, vote TEXT, PRIMARY KEY (bill, officeholder_id));
CREATE TABLE results (
    district TEXT, precinct TEXT, candidate TEXT, ballots INTEGER, officeholder_id INTEGER,
    UNIQUE (district, precinct, candidate)
);
CREATE VIEW votes AS
SELECT v.bill, v.officeholder_id, COALESCE(r.vote, MIN(v.vote)) AS vote
FROM vote_rows v
JOIN officeholders o ON o.id = v.officeholder_id
LEFT JOIN rulings r ON r.bill = v.bill AND r.officeholder_id = v.officeholder_id
WHERE v.dropped = 0 AND v.vote_date BETWEEN o.term_start AND o.term_end
GROUP BY v.bill, v.officeholder_id
HAVING r.vote IS NOT NULL OR COUNT(DISTINCT v.vote) = 1;
CREATE VIEW winners AS
SELECT district, candidate, officeholder_id, ballots FROM (
    SELECT district, candidate, MAX(officeholder_id) AS officeholder_id, SUM(ballots) AS ballots,
           RANK() OVER (PARTITION BY district ORDER BY SUM(ballots) DESC) AS place
    FROM results GROUP BY district, candidate
) WHERE place = 1;
