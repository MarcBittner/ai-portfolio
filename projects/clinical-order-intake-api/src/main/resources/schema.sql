CREATE TABLE IF NOT EXISTS patient_phi (
  token VARCHAR(16) PRIMARY KEY,
  full_name VARCHAR(120) NOT NULL,
  dob DATE NOT NULL
);
CREATE TABLE IF NOT EXISTS test_order (
  id VARCHAR(16) PRIMARY KEY,
  idem_key VARCHAR(80) UNIQUE,
  patient_token VARCHAR(16) NOT NULL REFERENCES patient_phi(token),
  clinician_id VARCHAR(40) NOT NULL,
  panel VARCHAR(40) NOT NULL,
  sample_type VARCHAR(20) NOT NULL,
  status VARCHAR(20) NOT NULL,
  last_seq INT NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_order_status ON test_order(status);
CREATE TABLE IF NOT EXISTS lab_event (
  event_id VARCHAR(40) PRIMARY KEY,
  order_id VARCHAR(16) NOT NULL,
  seq INT NOT NULL,
  type VARCHAR(20) NOT NULL,
  applied BOOLEAN NOT NULL
);
