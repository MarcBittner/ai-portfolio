CREATE SCHEMA src; CREATE SCHEMA bronze; CREATE SCHEMA silver; CREATE SCHEMA gold; CREATE SCHEMA oldenv; CREATE SCHEMA newenv; CREATE SCHEMA ops;

CREATE TABLE src.ticket (ticket_id BIGINT, site VARCHAR, business_date DATE, guests INTEGER, amount DECIMAL(12,2), row_version BIGINT);
CREATE TABLE src.pos_sale (sale_id BIGINT, site VARCHAR, business_date DATE, category VARCHAR, amount DECIMAL(12,2), row_version BIGINT);

CREATE TABLE bronze.ticket (ticket_id BIGINT, site VARCHAR, business_date DATE, guests INTEGER, amount DECIMAL(12,2), row_version BIGINT, run_id INTEGER);
CREATE TABLE bronze.pos_sale (sale_id BIGINT, site VARCHAR, business_date DATE, category VARCHAR, amount DECIMAL(12,2), row_version BIGINT, run_id INTEGER);

CREATE TABLE silver.ticket (ticket_id BIGINT PRIMARY KEY, site VARCHAR, business_date DATE, guests INTEGER, amount DECIMAL(12,2), row_version BIGINT);
CREATE TABLE silver.pos_sale (sale_id BIGINT PRIMARY KEY, site VARCHAR, business_date DATE, category VARCHAR, amount DECIMAL(12,2), row_version BIGINT);

CREATE TABLE ops.watermark (source VARCHAR PRIMARY KEY, row_version BIGINT);
INSERT INTO ops.watermark VALUES ('ticket', 0), ('pos_sale', 0);
CREATE TABLE ops.run (run_id INTEGER, run_date DATE, status VARCHAR);
CREATE TABLE ops.activity (run_id INTEGER, step INTEGER, name VARCHAR, status VARCHAR, attempts INTEGER, rows_moved INTEGER, note VARCHAR);
CREATE TABLE ops.alert (run_id INTEGER, activity VARCHAR, message VARCHAR, addressed_to VARCHAR);
