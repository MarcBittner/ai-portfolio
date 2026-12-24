-- Open a request
SELECT id, title, status, assigned_to AS owner, closed_on FROM service_requests WHERE id = 1;

-- Newest requests
SELECT id, title, assigned_to AS owner FROM service_requests ORDER BY id DESC LIMIT 5;

-- Close a request
UPDATE service_requests SET status = 'closed', closed_on = DATE '2025-06-02' WHERE id = 1;
