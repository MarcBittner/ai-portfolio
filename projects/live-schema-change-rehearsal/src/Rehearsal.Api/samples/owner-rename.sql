START TRANSACTION;

ALTER TABLE service_requests RENAME COLUMN assigned_to TO owner_email;

ALTER TABLE service_requests ADD priority integer NOT NULL DEFAULT 3;

CREATE INDEX "IX_service_requests_site_id_status" ON service_requests (site_id, status);

ALTER TABLE service_requests ADD CONSTRAINT "FK_service_requests_sites_site_id"
  FOREIGN KEY (site_id) REFERENCES sites (id) ON DELETE CASCADE;

INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20250602091500_OwnerEmailAndPriority', '8.0.11');

COMMIT;
