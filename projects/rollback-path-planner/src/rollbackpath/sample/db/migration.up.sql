/*migration='20261112_0142_feedback_channel.js'*/
ALTER TABLE feedback
  ADD COLUMN channel VARCHAR(20) NOT NULL AFTER message,
  MODIFY COLUMN status ENUM('new','shared','hidden','in_review') NOT NULL DEFAULT 'new';

ALTER TABLE staff RENAME COLUMN unit_name TO unit_label;

CREATE TABLE feedback_media (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  feedback_id BIGINT UNSIGNED NOT NULL,
  object_key VARCHAR(255) NOT NULL,
  PRIMARY KEY (id),
  KEY idx_feedback (feedback_id)
);
