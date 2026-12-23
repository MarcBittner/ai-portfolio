DROP TABLE IF EXISTS erp_documents, events, inbox, order_lines, orders, supplier_ids, contracts, suppliers, tenants CASCADE;

CREATE TABLE tenants (id text PRIMARY KEY, name text NOT NULL, api_key text NOT NULL UNIQUE, overrides jsonb NOT NULL);
CREATE TABLE suppliers (
  id serial PRIMARY KEY, tenant_id text NOT NULL REFERENCES tenants, name text NOT NULL, tax_id text NOT NULL,
  UNIQUE (tenant_id, tax_id));
-- One supplier, many numbers: each system knows it by its own.
CREATE TABLE supplier_ids (
  tenant_id text NOT NULL, source text NOT NULL, ref text NOT NULL, supplier_id int NOT NULL REFERENCES suppliers,
  PRIMARY KEY (tenant_id, source, ref));
CREATE TABLE contracts (
  tenant_id text NOT NULL, ref text NOT NULL, supplier_id int NOT NULL REFERENCES suppliers, title text NOT NULL,
  ceiling numeric(12,2) NOT NULL, terms_days int NOT NULL, currency text NOT NULL, ends date NOT NULL,
  PRIMARY KEY (tenant_id, ref));
CREATE TABLE orders (
  id serial PRIMARY KEY, tenant_id text NOT NULL, source text NOT NULL, external_id text NOT NULL, version int NOT NULL,
  supplier_id int REFERENCES suppliers, supplier_ref text NOT NULL, supplier_name text NOT NULL, tax_id text NOT NULL,
  currency text NOT NULL, terms_days int NOT NULL, status text NOT NULL, issues jsonb NOT NULL DEFAULT '[]',
  erp_mode text NOT NULL DEFAULT 'ok', erp_document text,
  UNIQUE (tenant_id, source, external_id));
-- Contracts and orders are many-to-many: the link is the order line.
CREATE TABLE order_lines (
  tenant_id text NOT NULL, order_id int NOT NULL REFERENCES orders ON DELETE CASCADE, line_no int NOT NULL,
  description text NOT NULL, amount numeric(12,2) NOT NULL, contract_ref text NOT NULL,
  PRIMARY KEY (order_id, line_no));
CREATE TABLE inbox (
  tenant_id text NOT NULL, source text NOT NULL, external_id text NOT NULL, version int NOT NULL,
  body_hash text NOT NULL, order_id int REFERENCES orders ON DELETE CASCADE,
  PRIMARY KEY (tenant_id, source, external_id, version));
CREATE TABLE events (
  id serial PRIMARY KEY, tenant_id text NOT NULL, order_id int NOT NULL REFERENCES orders ON DELETE CASCADE,
  step text NOT NULL, detail text NOT NULL);
-- Stands in for the customer's ERP. The unique key is what makes a repeated post harmless.
CREATE TABLE erp_documents (
  tenant_id text NOT NULL, idempotency_key text NOT NULL, number serial, amount numeric(12,2) NOT NULL,
  PRIMARY KEY (tenant_id, idempotency_key));

DO $$ BEGIN
  CREATE ROLE procsync_api NOLOGIN;
EXCEPTION WHEN duplicate_object OR unique_violation THEN NULL;
END $$;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO procsync_api;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO procsync_api;

DO $$ DECLARE t text; BEGIN
  FOREACH t IN ARRAY ARRAY['suppliers','supplier_ids','contracts','orders','order_lines','inbox','events','erp_documents']
  LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY own_tenant ON %I USING (tenant_id = current_setting(''app.tenant'', true))', t);
  END LOOP;
END $$;
