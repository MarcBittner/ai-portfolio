/*service='api',route='POST /v2/feedback'*/
INSERT INTO feedback (staff_id, message, rating, channel) VALUES (?, ?, ?, ?);

/*service='api',route='POST /v2/feedback/batch',flag='offline_batch'*/
INSERT INTO feedback (staff_id, message, channel) VALUES (?, ?, 'offline'), (?, ?, 'offline');

/*service='api',route='POST /v2/feedback/{id}/review',flag='manager_review'*/
UPDATE feedback SET status = 'in_review' WHERE id = ?;

/*service='api',route='GET /v2/feedback'*/
SELECT f.id, f.message, f.rating, f.channel, f.created_at FROM feedback f WHERE f.staff_id = ? AND f.status <> 'hidden' ORDER BY f.created_at DESC LIMIT 50;

/*service='api',route='GET /v2/staff/{id}'*/
SELECT id, full_name, unit_label, photo_url FROM staff WHERE id = ? AND active = 1;

/*service='api',route='PUT /v2/staff/{id}/unit'*/
UPDATE staff SET unit_label = ? WHERE id = ?;

/*service='api',route='POST /v2/feedback/{id}/hide'*/
UPDATE feedback SET status = 'hidden' WHERE id = ?;

/*service='digest-worker',route='daily digest'*/
SELECT s.id, s.full_name, s.unit_label, COUNT(*) AS notes, COUNT(m.id) AS photos
FROM staff s JOIN feedback f ON f.staff_id = s.id LEFT JOIN feedback_media m ON m.feedback_id = f.id
WHERE f.status = 'new' AND f.created_at > DATE_SUB(NOW(), INTERVAL 1 DAY)
GROUP BY s.id;

/*service='digest-worker',route='daily digest'*/
UPDATE feedback SET status = 'shared' WHERE staff_id = ? AND status = 'new';

/*service='digest-worker',route='daily digest'*/
INSERT INTO digest_runs (staff_id, sent_at) VALUES (?, NOW());
