SET lock_timeout = '2s';

ALTER TABLE service_requests ADD closed_on date;

ALTER TABLE service_requests ALTER COLUMN title TYPE varchar(300);

SET lock_timeout = 0;

CREATE INDEX CONCURRENTLY "IX_service_requests_status_opened_on"
  ON service_requests (status, opened_on);
