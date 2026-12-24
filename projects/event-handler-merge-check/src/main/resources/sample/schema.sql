CREATE TABLE stock (
  sku      VARCHAR(20) PRIMARY KEY,
  on_hand  INT NOT NULL
);
CREATE TABLE reservation (
  order_id VARCHAR(20) PRIMARY KEY,
  sku      VARCHAR(20) NOT NULL,
  quantity INT NOT NULL,
  status   VARCHAR(10) NOT NULL
);
INSERT INTO stock VALUES ('LAMP', 10);
