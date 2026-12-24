-- Open a request
SELECT id, title, contact_channel FROM service_requests WHERE id = 1;

-- Newest requests
SELECT id, title, contact_channel FROM service_requests ORDER BY id DESC LIMIT 5;

-- File a request
INSERT INTO service_requests (site_id, title, contact_channel, opened_on)
VALUES (7, 'Lift stuck on floor 2', 'web', DATE '2025-06-02');

-- Close a request
UPDATE service_requests SET status = 'closed' WHERE id = 1;
