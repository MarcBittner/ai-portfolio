-- Open a request
SELECT id, title, status, owner_email AS owner FROM service_requests WHERE id = 1;

-- Crew queue
SELECT id, title, owner_email AS owner FROM service_requests
WHERE owner_email = 'crew-3@example.org' ORDER BY id DESC LIMIT 5;

-- Newest requests
SELECT id, title, owner_email AS owner FROM service_requests ORDER BY id DESC LIMIT 5;

-- File a request
INSERT INTO service_requests (site_id, title, owner_email, opened_on)
VALUES (7, 'Lift stuck on floor 2', 'crew-3@example.org', DATE '2025-06-02');

-- Reassign a request
UPDATE service_requests SET owner_email = 'crew-9@example.org' WHERE id = 1;
