DROP TABLE IF EXISTS report, plan_move, plan_hire, item_points, roadmap_item, velocity, engineer;

CREATE TABLE engineer (id INT PRIMARY KEY, name VARCHAR(40) NOT NULL, stream VARCHAR(20) NOT NULL);
CREATE TABLE velocity (stream VARCHAR(20), sprint INT, points DECIMAL(6,1) NOT NULL, engineers INT NOT NULL, PRIMARY KEY (stream, sprint));
CREATE TABLE roadmap_item (
  id INT PRIMARY KEY, name VARCHAR(100) NOT NULL, customer VARCHAR(80) NOT NULL,
  target_sprint INT NOT NULL, promised BOOLEAN NOT NULL, priority INT NOT NULL, deferred BOOLEAN NOT NULL DEFAULT FALSE);
CREATE TABLE item_points (item_id INT, stream VARCHAR(20), points INT NOT NULL, PRIMARY KEY (item_id, stream),
  FOREIGN KEY (item_id) REFERENCES roadmap_item(id));
CREATE TABLE plan_hire (id INT PRIMARY KEY, stream VARCHAR(20) NOT NULL, start_sprint INT NOT NULL);
CREATE TABLE plan_move (engineer_id INT PRIMARY KEY, to_stream VARCHAR(20) NOT NULL, FOREIGN KEY (engineer_id) REFERENCES engineer(id));
CREATE TABLE report (id INT AUTO_INCREMENT PRIMARY KEY, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, body TEXT NOT NULL, statuses TEXT NOT NULL);

INSERT INTO engineer VALUES
 (1,'Priya','Mobile'),(2,'Marcus','Mobile'),(3,'Lena','Web'),(4,'Tomas','Web'),
 (5,'Aisha','Server'),(6,'Ben','Server'),(7,'Ravi','Server'),(8,'Sofia','Integrations'),(9,'Owen','Integrations'),(10,'Hana','Desktop');

INSERT INTO velocity VALUES
 ('Mobile',-5,17,2),('Mobile',-4,19,2),('Mobile',-3,15,2),('Mobile',-2,18,2),('Mobile',-1,20,2),('Mobile',0,18,2),
 ('Web',-5,20,2),('Web',-4,18,2),('Web',-3,22,2),('Web',-2,19,2),('Web',-1,21,2),('Web',0,20,2),
 ('Server',-5,25,3),('Server',-4,28,3),('Server',-3,21,3),('Server',-2,27,3),('Server',-1,24,3),('Server',0,27,3),
 ('Integrations',-5,15,2),('Integrations',-4,16,2),('Integrations',-3,11,2),('Integrations',-2,17,2),('Integrations',-1,13,2),('Integrations',0,16,2),
 ('Desktop',-5,8,1),('Desktop',-4,7,1),('Desktop',-3,9,1),('Desktop',-2,8,1),('Desktop',-1,6,1),('Desktop',0,8,1);

INSERT INTO roadmap_item (id,name,customer,target_sprint,promised,priority) VALUES
 (1,'Lot and serial capture on handheld scanners','a medical distributor',4,TRUE,1),
 (2,'Wave picking for high-volume warehouses','a 3PL',6,TRUE,2),
 (3,'Cycle count dashboard','warehouse supervisors',7,FALSE,3),
 (4,'Two-way ERP sync for purchase orders','a manufacturer',7,TRUE,4),
 (5,'Carrier label printing from the desktop client','shipping teams',8,FALSE,5),
 (6,'Demand forecast screen for planners','distribution buyers',10,FALSE,6),
 (7,'Shared inventory service for the next platform','product engineering',12,FALSE,7);

INSERT INTO item_points VALUES
 (1,'Mobile',60),(1,'Server',40),(1,'Integrations',30),
 (2,'Mobile',45),(2,'Server',60),(2,'Web',40),
 (3,'Web',70),(3,'Server',30),
 (4,'Integrations',95),(4,'Server',40),
 (5,'Desktop',60),(5,'Server',20),
 (6,'Web',80),(6,'Server',60),(6,'Integrations',24),
 (7,'Server',90),(7,'Web',20);
