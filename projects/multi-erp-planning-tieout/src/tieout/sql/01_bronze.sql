-- Bronze: the lines as they were read, with file line number and raw text. Nothing is changed here.
CREATE TABLE bronze_line (
  source VARCHAR, line_no INTEGER, raw VARCHAR, doc VARCHAR, item VARCHAR, customer VARCHAR,
  qty BIGINT, amount BIGINT, unit VARCHAR, currency VARCHAR, ship_date DATE, fiscal VARCHAR, family_code VARCHAR
);
CREATE TABLE bronze_control (source VARCHAR, file VARCHAR, row_count BIGINT, qty BIGINT, amount BIGINT, currency VARCHAR);

CREATE TABLE product (sku VARCHAR, descr VARCHAR, family VARCHAR, case_pack INTEGER, price_cents INTEGER, gtin VARCHAR);
CREATE TABLE customer (key VARCHAR, name VARCHAR, channel VARCHAR);
CREATE TABLE family (code VARCHAR, family VARCHAR);
CREATE TABLE item_master (source VARCHAR, item VARCHAR, descr VARCHAR, gtin VARCHAR, unit VARCHAR, eaches INTEGER, family_code VARCHAR);
CREATE TABLE item_crosswalk (source VARCHAR, item VARCHAR, sku VARCHAR, valid_from DATE, valid_to DATE);
CREATE TABLE customer_crosswalk (source VARCHAR, customer VARCHAR, key VARCHAR, name VARCHAR);
CREATE TABLE fx (currency VARCHAR, rate_e4 INTEGER);
CREATE TABLE left_out (source VARCHAR, item VARCHAR, reason VARCHAR);
CREATE TABLE pack_confirmed (source VARCHAR, item VARCHAR, unit VARCHAR);
CREATE TABLE mix_basis (customer VARCHAR, family VARCHAR, basis VARCHAR);
CREATE TABLE calendar (day DATE, fiscal VARCHAR, period VARCHAR, workday BOOLEAN);

-- Whole cents, half away from zero, in integers: a float would lose the penny this is about.
CREATE MACRO to_usd(amount, rate_e4) AS CAST(sign(amount) * ((abs(amount) * rate_e4 + 5000) // 10000) AS BIGINT);
