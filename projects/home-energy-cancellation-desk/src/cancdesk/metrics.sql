-- name: finance
-- Finance: every contract signed, cancelled ones over all of them. Open projects and cooling-off cancellations stay in.
SELECT id, status = 'cancelled' AS hit FROM projects;
-- name: consumer
-- Consumer: cancellations after the 3 day cooling-off window, over all projects past that window.
SELECT id, status = 'cancelled' AS hit FROM projects
WHERE NOT (status = 'cancelled' AND close_day <= 3);
-- name: operations
-- Operations: cancellations only once a project has reached permitting.
SELECT id, status = 'cancelled' AS hit FROM projects WHERE stage IN ('permit', 'install scheduled');
-- name: agreed
-- Agreed: finished projects (installed or cancelled) past the cooling-off window. Open ones are not decided yet.
SELECT id, status = 'cancelled' AS hit FROM projects
WHERE status IN ('cancelled', 'installed') AND NOT (status = 'cancelled' AND close_day <= 3);
