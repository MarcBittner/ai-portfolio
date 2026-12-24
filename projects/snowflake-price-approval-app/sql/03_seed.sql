DELETE FROM price_request;
DELETE FROM app_user;
DELETE FROM discount_policy;
DELETE FROM product;
INSERT INTO product VALUES
  ('PMP-200', 'Process pump P200', 'Pumps', 4200, 2650),
  ('PMP-450', 'Process pump P450', 'Pumps', 9800, 6400),
  ('VLV-080', 'Control valve 80 mm', 'Valves', 1350, 720),
  ('VLV-150', 'Control valve 150 mm', 'Valves', 2900, 1650),
  ('SNS-TP', 'Temperature and pressure sensor', 'Sensors', 260, 105),
  ('SNS-FL', 'Flow meter', 'Sensors', 1900, 980),
  ('SVC-24', '24 month service plan', 'Service', 3600, 1500);
INSERT INTO discount_policy VALUES
  ('Pumps', 8, 18, 25),
  ('Valves', 10, 20, 32),
  ('Sensors', 12, 25, 40),
  ('Service', 5, 15, 45);
INSERT INTO app_user VALUES
  ('NORA.LIND', 'Nora Lind', 'rep', 'North'),
  ('MATEO.RUIZ', 'Mateo Ruiz', 'rep', 'South'),
  ('IVA.KOVAC', 'Iva Kovac', 'manager', 'North'),
  ('JONAS.WEBER', 'Jonas Weber', 'manager', 'South'),
  ('PRIYA.SHAH', 'Priya Shah', 'director', NULL);
INSERT INTO price_request VALUES
  ('PR-1001', 'North', 'Nordhaven Water', 'PMP-450', 12, 12, 'Competitive tender', 'NORA.LIND', CAST(CURRENT_TIMESTAMP AS TIMESTAMP) - INTERVAL '3 days', 'open', NULL, NULL),
  ('PR-1002', 'South', 'Iberia Chemicals', 'VLV-150', 40, 9, 'Volume order', 'MATEO.RUIZ', CAST(CURRENT_TIMESTAMP AS TIMESTAMP) - INTERVAL '5 days', 'open', NULL, NULL),
  ('PR-1003', 'North', 'Baltic Paper', 'SNS-TP', 300, 27, 'Renewal at risk', 'NORA.LIND', CAST(CURRENT_TIMESTAMP AS TIMESTAMP) - INTERVAL '1 days', 'open', NULL, NULL),
  ('PR-1004', 'South', 'Adria Utilities', 'PMP-200', 6, 22, 'Competitive tender', 'MATEO.RUIZ', CAST(CURRENT_TIMESTAMP AS TIMESTAMP) - INTERVAL '2 days', 'open', NULL, NULL),
  ('PR-1005', 'North', 'Fjord Foods', 'SVC-24', 15, 4, 'Volume order', 'NORA.LIND', CAST(CURRENT_TIMESTAMP AS TIMESTAMP) - INTERVAL '1 days', 'open', NULL, NULL),
  ('PR-1006', 'South', 'Sierra Dairy', 'SNS-FL', 20, 13, 'New account', 'MATEO.RUIZ', CAST(CURRENT_TIMESTAMP AS TIMESTAMP) - INTERVAL '4 days', 'open', NULL, NULL),
  ('PR-1007', 'North', 'Nordhaven Water', 'VLV-080', 60, 19, 'Framework agreement', 'NORA.LIND', CAST(CURRENT_TIMESTAMP AS TIMESTAMP) - INTERVAL '6 days', 'open', NULL, NULL),
  ('PR-1008', 'South', 'Iberia Chemicals', 'PMP-450', 4, 31, 'Competitive tender', 'MATEO.RUIZ', CAST(CURRENT_TIMESTAMP AS TIMESTAMP) - INTERVAL '1 days', 'open', NULL, NULL);
