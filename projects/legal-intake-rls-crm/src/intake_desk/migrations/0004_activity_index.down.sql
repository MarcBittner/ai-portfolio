-- migrate:no-transaction
-- step: drop the index
drop index concurrently if exists activities_lead_created_idx;
