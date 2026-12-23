CREATE TABLE landing (batch INT, seq INT, system VARCHAR, entity VARCHAR, key VARCHAR, op VARCHAR, payload JSON);

CREATE TABLE hub_customer (customer_hk VARCHAR PRIMARY KEY, tax_id VARCHAR, load_batch INT, record_source VARCHAR);
CREATE TABLE hub_contract (contract_hk VARCHAR PRIMARY KEY, contract_id VARCHAR, load_batch INT, record_source VARCHAR);
CREATE TABLE hub_invoice_line (line_hk VARCHAR PRIMARY KEY, line_id VARCHAR, load_batch INT, record_source VARCHAR);
CREATE TABLE link_line_contract (link_hk VARCHAR PRIMARY KEY, line_hk VARCHAR, contract_hk VARCHAR,
  customer_hk VARCHAR, load_batch INT);

CREATE TABLE sat_customer (customer_hk VARCHAR, system VARCHAR, name VARCHAR, hashdiff VARCHAR, load_batch INT);
CREATE TABLE sat_contract (contract_hk VARCHAR, customer_hk VARCHAR, rebate_rate DECIMAL(6,4),
  effective_from DATE, hashdiff VARCHAR, load_batch INT);
CREATE TABLE sat_invoice_line (line_hk VARCHAR, sale_date DATE, amount DECIMAL(12,2), is_deleted BOOLEAN,
  seq INT, hashdiff VARCHAR, load_batch INT);
