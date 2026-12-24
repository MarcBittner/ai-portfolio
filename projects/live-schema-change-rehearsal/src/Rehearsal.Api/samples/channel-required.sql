START TRANSACTION;

UPDATE service_requests SET contact_channel = 'unknown' WHERE contact_channel IS NULL;

ALTER TABLE service_requests ALTER COLUMN contact_channel SET NOT NULL;

ALTER TABLE service_requests ALTER COLUMN contact_channel SET DEFAULT 'unknown';

INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20250616083000_ContactChannelRequired', '8.0.11');

COMMIT;
