DROP TABLE feedback_media;

ALTER TABLE staff RENAME COLUMN unit_label TO unit_name;

ALTER TABLE feedback
  DROP COLUMN channel,
  MODIFY COLUMN status ENUM('new','shared','hidden') NOT NULL DEFAULT 'new';
