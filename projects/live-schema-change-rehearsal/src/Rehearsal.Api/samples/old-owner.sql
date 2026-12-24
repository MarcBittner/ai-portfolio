-- Open a request
SELECT id, title, status, assigned_to AS owner FROM service_requests WHERE id = 1;

-- Crew queue
SELECT id, title, assigned_to AS owner FROM service_requests
WHERE assigned_to = 'crew-3@example.org' ORDER BY id DESC LIMIT 5;

-- Newest requests
SELECT id, title, assigned_to AS owner FROM service_requests ORDER BY id DESC LIMIT 5;

-- File a request
INSERT INTO service_requests (site_id, title, assigned_to, opened_on)
VALUES (7, 'Lift stuck on floor 2', 'crew-3@example.org', DATE '2025-06-02');

-- Reassign a request
UPDATE service_requests SET assigned_to = 'crew-9@example.org' WHERE id = 1;
