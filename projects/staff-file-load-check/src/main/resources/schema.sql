CREATE TABLE IF NOT EXISTS sandbox (
  id CHAR(36) PRIMARY KEY,
  created TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  KEY by_age (created)
);
CREATE TABLE IF NOT EXISTS staff (
  sandbox CHAR(36) NOT NULL,
  sourced_id VARCHAR(64) NOT NULL,
  given_name VARCHAR(80) NOT NULL,
  family_name VARCHAR(80) NOT NULL,
  email VARCHAR(160) NOT NULL,
  role VARCHAR(20) NOT NULL,
  school_id VARCHAR(64) NOT NULL,
  school_name VARCHAR(120) NOT NULL,
  active BOOLEAN NOT NULL,
  PRIMARY KEY (sandbox, sourced_id),
  FOREIGN KEY (sandbox) REFERENCES sandbox (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS evaluation (
  sandbox CHAR(36) NOT NULL,
  id INT NOT NULL,
  teacher_id VARCHAR(64) NOT NULL,
  evaluator_id VARCHAR(64) NOT NULL,
  form VARCHAR(60) NOT NULL,
  due DATE NOT NULL,
  PRIMARY KEY (sandbox, id),
  FOREIGN KEY (sandbox) REFERENCES sandbox (id) ON DELETE CASCADE
);
