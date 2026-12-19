-- migrate:no-transaction
-- Expand / contract: add a NOT NULL column to a live table without a long lock or a table rewrite.
-- step: add the column as nullable (catalog change only)
alter table leads add column priority smallint;
-- step: backfill in batches of 500 (repeat until no rows change)
-- repeat
update leads set priority = case when coalesce(score, 0) >= 75 then 1 when coalesce(score, 0) >= 45 then 2 else 3 end
 where id in (select id from leads where priority is null limit 500);
-- step: add the rule as NOT VALID (no scan, brief lock)
alter table leads add constraint leads_priority_nn check (priority is not null) not valid;
-- step: validate it (scans the table, but only blocks DDL, not reads or writes)
alter table leads validate constraint leads_priority_nn;
-- step: set NOT NULL (uses the validated constraint, no second scan) and a default for new rows
alter table leads alter column priority set not null;
alter table leads alter column priority set default 3;
-- step: drop the helper constraint
alter table leads drop constraint leads_priority_nn;
