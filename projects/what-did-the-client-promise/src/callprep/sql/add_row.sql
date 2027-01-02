INSERT INTO crm_row (client_id, row_id, kind, happened_at, text) VALUES (%s, %s, %s, %s, %s)
ON CONFLICT (client_id, row_id) DO NOTHING;
