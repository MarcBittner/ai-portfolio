CREATE SCHEMA bi;

CREATE TABLE bi.dim_program (program_key int PRIMARY KEY, program_name text NOT NULL, product text NOT NULL);
CREATE TABLE bi.dim_date (date_key date PRIMARY KEY, month_start date NOT NULL, weekday text NOT NULL);
CREATE TABLE bi.dim_category (category_key int PRIMARY KEY, category_name text NOT NULL);
CREATE TABLE bi.fact_card_txn (
  txn_key bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  processor_ref text NOT NULL,
  program_key int NOT NULL REFERENCES bi.dim_program,
  category_key int NOT NULL REFERENCES bi.dim_category,
  authorized_at timestamp NOT NULL,
  posted_date date NOT NULL REFERENCES bi.dim_date,
  amount_cents bigint NOT NULL
);
CREATE TABLE bi.processor_file_line (
  processor_ref text PRIMARY KEY,
  program_key int NOT NULL REFERENCES bi.dim_program,
  settle_date date NOT NULL REFERENCES bi.dim_date,
  amount_cents bigint NOT NULL
);
