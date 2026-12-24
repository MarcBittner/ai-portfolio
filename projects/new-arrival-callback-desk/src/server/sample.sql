INSERT INTO clock VALUES ('2026-11-12 10:00', 'ASKED_FIRST');
INSERT INTO store VALUES (1, 'Harbor Street'), (2, 'Mill Road');
INSERT INTO piece VALUES
  ('LINDEN-M', 'Linden wool coat', 'M', 42000), ('LINDEN-L', 'Linden wool coat', 'L', 42000),
  ('TERN-38', 'Tern ankle boots', '38', 26000), ('FENNEL-S', 'Fennel cardigan', 'S', 14500), ('FENNEL-M', 'Fennel cardigan', 'M', 14500);
INSERT INTO client (id, name, spend_cents, texts_ok, stopped_on, last_text, last_text_store, open_return) VALUES
  (1, 'Ava Lindgren', 64000, true, NULL, '2026-10-02 11:00', 1, NULL),
  (2, 'Priya Nair', 390000, true, NULL, '2026-10-20 15:00', 1, NULL),
  (3, 'Marcus Bell', 120000, true, NULL, '2026-11-09 16:00', 2, NULL),
  (4, 'Ines Okafor', 210000, true, NULL, '2026-09-28 12:00', 1, NULL),
  (5, 'Elena Ruiz', 95000, true, NULL, '2026-11-08 13:00', 2, NULL),
  (6, 'Tomas Weber', 58000, true, NULL, NULL, NULL, NULL),
  (7, 'Freya Holm', 77000, false, '2026-11-01 09:00', '2026-11-01 08:55', 1, NULL),
  (8, 'Dana Osei', 41000, true, NULL, NULL, NULL, NULL),
  (9, 'Yusuf Demir', 133000, true, NULL, NULL, NULL, NULL),
  (10, 'Leo Brandt', 180000, true, NULL, '2026-10-11 10:00', 1, 'coat with an open seam, brought back 10 Nov');
ALTER TABLE client ALTER COLUMN id RESTART WITH 11;
INSERT INTO wish VALUES
  (1, 'LINDEN-M', 'ASKED', '2026-11-03 12:10', 'Asked in store on 3 Nov'),
  (2, 'LINDEN-M', 'ASKED', '2026-11-05 17:30', 'Asked by text on 5 Nov'),
  (3, 'FENNEL-M', 'ASKED', '2026-11-09 15:00', 'Asked in store on 9 Nov'),
  (4, 'TERN-38', 'TASTE', '2026-11-12 09:00', 'Bought three pairs of boots in size 38'),
  (5, 'TERN-38', 'TASTE', '2026-11-12 09:00', 'Bought two pairs of boots in size 38'),
  (6, 'TERN-38', 'ASKED', '2026-10-28 14:00', 'Asked in store on 28 Oct'),
  (7, 'FENNEL-S', 'ASKED', '2026-10-25 11:00', 'Asked in store on 25 Oct'),
  (8, 'FENNEL-S', 'ASKED', '2026-11-10 13:00', 'Asked in store on 10 Nov'),
  (9, 'FENNEL-S', 'ASKED', '2026-11-11 10:00', 'Asked by phone on 11 Nov'),
  (10, 'FENNEL-M', 'TASTE', '2026-11-12 09:00', 'Bought two cardigans in size M');
INSERT INTO purchase VALUES (6, 'TERN-38', '2026-11-10 20:15', 'online');
INSERT INTO stock_event VALUES
  ('delivery-1101', 1, 'LINDEN-M', 1, 'delivery', '2026-11-12 09:00'),
  ('delivery-1102', 1, 'TERN-38', 2, 'delivery', '2026-11-12 09:00'),
  ('delivery-1103', 1, 'FENNEL-S', 1, 'delivery', '2026-11-12 09:00'),
  ('delivery-1104', 1, 'FENNEL-M', 3, 'delivery', '2026-11-12 09:00'),
  ('delivery-2101', 2, 'LINDEN-M', 1, 'delivery', '2026-11-11 09:00'),
  ('delivery-2102', 2, 'FENNEL-S', 2, 'delivery', '2026-11-11 09:00');
