-- migrate:no-transaction
-- The lead timeline filters activities by lead_id. Without this index it scans the whole table.
-- step: build the index without blocking writes
create index concurrently if not exists activities_lead_created_idx on activities (lead_id, created_at desc);
-- step: refresh planner statistics
analyze activities;
