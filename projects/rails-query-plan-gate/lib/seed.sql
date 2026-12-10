DROP TABLE IF EXISTS vehicles, service_entries, fuel_entries, issues, seed_version;

CREATE TABLE vehicles (
  id bigint PRIMARY KEY, account_id int NOT NULL, name text NOT NULL, vin text NOT NULL, status text NOT NULL
);
INSERT INTO vehicles
SELECT g, 1 + (g - 1) % 20, 'Unit ' || g, 'VIN' || lpad(g::text, 9, '0'),
       CASE WHEN g % 11 = 0 THEN 'in_shop' ELSE 'active' END
FROM generate_series(1, 2000) g;
CREATE UNIQUE INDEX index_vehicles_on_vin ON vehicles (vin);
CREATE INDEX index_vehicles_on_account_id ON vehicles (account_id);

CREATE TABLE service_entries (
  id bigint PRIMARY KEY, vehicle_id bigint NOT NULL, completed_at timestamp NOT NULL, total_cents int NOT NULL
);
INSERT INTO service_entries
SELECT g, 1 + (g - 1) % 2000, timestamp '2025-01-01' + (g * interval '17 minutes'), 4000 + (g * 37) % 90000
FROM generate_series(1, 60000) g;
CREATE INDEX index_service_entries_on_vehicle_id ON service_entries (vehicle_id);
CREATE INDEX index_service_entries_on_completed_at ON service_entries (completed_at);

CREATE TABLE fuel_entries (
  id bigint PRIMARY KEY, vehicle_id bigint NOT NULL, vendor_name text NOT NULL, liters int NOT NULL,
  cost_cents int NOT NULL, fueled_at timestamp NOT NULL
);
INSERT INTO fuel_entries
SELECT g, 1 + (g * 7) % 2000, 'Station ' || (g * 13) % 200, 20 + g % 80, 3000 + (g * 53) % 20000,
       timestamp '2025-01-01' + (g * interval '5 minutes')
FROM generate_series(1, 200000) g;
CREATE INDEX index_fuel_entries_on_vehicle_id_and_fueled_at ON fuel_entries (vehicle_id, fueled_at);

CREATE TABLE issues (
  id bigint PRIMARY KEY, vehicle_id bigint NOT NULL, state text NOT NULL, summary text NOT NULL
);
INSERT INTO issues
SELECT g, 1 + (g - 1) % 2000, CASE WHEN (g / 2000) % 10 = 0 THEN 'open' ELSE 'resolved' END, 'Issue ' || g
FROM generate_series(1, 40000) g;
CREATE INDEX index_issues_on_vehicle_id ON issues (vehicle_id);
CREATE INDEX index_issues_open_on_vehicle_id ON issues (vehicle_id) WHERE state = 'open';
