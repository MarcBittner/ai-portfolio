SET lock_timeout = '2s';

ALTER TABLE service_requests ADD owner_email varchar(200);

SET lock_timeout = 0;

DO $$
DECLARE
  lo bigint; hi bigint;
BEGIN
  SELECT min(id), max(id) INTO lo, hi FROM service_requests;
  WHILE lo <= hi LOOP
    UPDATE service_requests SET owner_email = assigned_to WHERE id >= lo AND id < lo + 5000;
    COMMIT;
    lo := lo + 5000;
  END LOOP;
END $$;

CREATE INDEX CONCURRENTLY "IX_service_requests_owner_email" ON service_requests (owner_email);
