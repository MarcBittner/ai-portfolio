CREATE TABLE vendors (
  vendor_code      VARCHAR2(8)  PRIMARY KEY,
  turnaround_days  NUMBER(4)    NOT NULL
)
/
CREATE TABLE assets (
  serial_no    VARCHAR2(20) PRIMARY KEY,
  part_no      VARCHAR2(20) NOT NULL,
  vendor_code  VARCHAR2(8)  NOT NULL REFERENCES vendors,
  status       VARCHAR2(16) NOT NULL
    CHECK (status IN ('SHIPPED_IN','RECEIVED','IN_REPAIR','AWAITING_PARTS','REPAIRED','RETURNED')),
  shipped_on   DATE NOT NULL,
  status_on    DATE NOT NULL
)
/
CREATE INDEX assets_vendor_status_ix ON assets (vendor_code, status, shipped_on)
/
CREATE TABLE allowed_moves (
  from_status VARCHAR2(16) NOT NULL,
  to_status   VARCHAR2(16) NOT NULL,
  PRIMARY KEY (from_status, to_status)
)
/
CREATE TABLE asset_audit (
  audit_id    NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  serial_no   VARCHAR2(20) NOT NULL,
  from_status VARCHAR2(16) NOT NULL,
  to_status   VARCHAR2(16) NOT NULL,
  event_on    DATE NOT NULL
)
/
CREATE TABLE feed_log (
  log_id   NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  msg_id   VARCHAR2(30) NOT NULL,
  line     VARCHAR2(200) NOT NULL,
  result   VARCHAR2(20) NOT NULL
)
/
CREATE INDEX feed_log_msg_ix ON feed_log (msg_id)
/
CREATE TABLE legacy_stage (
  row_no     NUMBER PRIMARY KEY,
  old_serial VARCHAR2(30),
  part_no    VARCHAR2(20),
  vendor     VARCHAR2(20),
  stat_cd    VARCHAR2(4),
  ship_dt    VARCHAR2(12)
)
/
CREATE TABLE conv_errors (
  row_no NUMBER PRIMARY KEY,
  reason VARCHAR2(20) NOT NULL
)
/
