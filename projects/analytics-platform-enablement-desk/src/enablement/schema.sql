CREATE TABLE users(name TEXT PRIMARY KEY, team TEXT, login TEXT);
CREATE TABLE matrix(team TEXT, tool TEXT, role TEXT, rule TEXT, approver TEXT);
CREATE TABLE grants(login TEXT, tool TEXT, role TEXT, last_used DATE);
CREATE TABLE requests(id TEXT PRIMARY KEY, login TEXT, tool TEXT, role TEXT, why TEXT, opened DATE, status TEXT,
                      note TEXT, hours DOUBLE);
CREATE TABLE warehouses(name TEXT PRIMARY KEY, team TEXT);
CREATE TABLE metering(month TEXT, warehouse TEXT, query_tag_team TEXT, credits DOUBLE);
CREATE TABLE licenses(tool TEXT PRIMARY KEY, seats INTEGER, active_30d INTEGER, seat_month_usd DOUBLE,
                      renews DATE);
CREATE TABLE runbooks(id TEXT PRIMARY KEY, title TEXT, signature TEXT, safe_to_restart BOOLEAN, steps TEXT);
CREATE TABLE incidents(id TEXT PRIMARY KEY, failed_at TEXT, system TEXT, job TEXT, error TEXT, status TEXT, note TEXT);
CREATE TABLE usage_weeks(week INTEGER, tool TEXT, active_users INTEGER);
CREATE TABLE doc_searches(topic TEXT, searches INTEGER, tickets INTEGER, has_guide BOOLEAN);
CREATE TABLE audit(n INTEGER, action TEXT, statement TEXT);
