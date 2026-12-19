-- migrate:no-transaction
-- step: drop the column
alter table leads drop column if exists priority;
