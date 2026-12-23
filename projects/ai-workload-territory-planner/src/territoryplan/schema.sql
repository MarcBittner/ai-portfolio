CREATE TABLE settings (annual_target REAL, quarter TEXT, quarter_target REAL, coverage_goal REAL);
INSERT INTO settings VALUES (1800000, 'Q1', 420000, 3.0);

CREATE TABLE stages (position INTEGER PRIMARY KEY, name TEXT, weight REAL);
INSERT INTO stages VALUES (1,'Discovery',0.10),(2,'Qualification',0.25),(3,'Technical validation',0.50),
 (4,'Implementation',0.80),(5,'Deployed',1.00);

CREATE TABLE accounts (
 id TEXT PRIMARY KEY, name TEXT, industry TEXT, monthly_credits INTEGER, data_in_platform INTEGER,
 sponsor TEXT, sponsor_title TEXT, renewal_month INTEGER, signals TEXT);
INSERT INTO accounts VALUES
 ('harborline','Harborline Freight','Logistics',9200,80,'Dana Whitfield','Chief Data Officer',3,'documents,forecasting'),
 ('meridian','Meridian Mutual','Insurance',14500,90,'Priya Raman','VP Claims Operations',8,'documents,regulated,knowledge'),
 ('northgate','Northgate Health Network','Healthcare',6100,55,'Luis Ortega','Chief Information Officer',5,'regulated,knowledge,tickets'),
 ('cobalt','Cobalt Retail Group','Retail',11800,75,'Mei Tanaka','SVP Merchandising',2,'forecasting,reviews'),
 ('ashford','Ashford Capital Services','Financial services',17300,95,'Owen Bright','Head of Analytics',11,'analysts,regulated,knowledge'),
 ('summit','Summit Components','Manufacturing',3400,40,'','',6,'forecasting,documents'),
 ('brightwater','Brightwater Energy','Utilities',5200,60,'Sara Nasser','Director of Data',9,'forecasting,tickets'),
 ('lantern','Lantern Media','Media',2500,35,'','',12,'reviews,analysts'),
 ('keystone','Keystone Credit Union','Banking',1800,30,'Ray Coleman','Chief Operating Officer',4,'tickets,knowledge,regulated'),
 ('pinecrest','Pinecrest Software','Software',8700,85,'Alicia Ford','VP Engineering',1,'tickets,analysts');

CREATE TABLE plays (
 id TEXT PRIMARY KEY, name TEXT, needs TEXT, unit TEXT, default_units INTEGER, tokens_per_unit INTEGER,
 credits_per_million REAL, base_credits INTEGER, questions TEXT, proof TEXT, talking_point TEXT);
INSERT INTO plays VALUES
 ('documents','Document extraction with SQL AI functions','documents','documents a month',40000,6000,6.0,300,
  'Which documents do people retype into a system today?|What does one wrong field cost?|Who signs off the extracted values?',
  'Field accuracy of at least 95% on 500 of your own documents, checked against what staff keyed in.',
  'Read contracts, claims and bills where the data already sits, with no copy sent to another vendor.'),
 ('assistant','Governed retrieval assistant','knowledge,regulated','questions a month',60000,9000,5.0,900,
  'Where do staff look for the answer today?|Which roles must not see which documents?|What may the assistant never answer?',
  'Cited answers to 100 real questions, scored by your experts, with access rules enforced.',
  'Answers come with sources and follow the same access rules as your tables.'),
 ('service','Support ticket triage and drafting','tickets','tickets a month',25000,5000,5.0,400,
  'How long does a ticket wait before the right team has it?|Which replies are written over and over?',
  'Routing matches your senior agents on 300 past tickets, and drafts need only light edits.',
  'Shorter queues without moving customer text out of your account.'),
 ('forecasting','Demand forecasting with models in place','forecasting','series forecast a month',50000,0,0,1800,
  'Which forecast drives a purchase or staffing decision?|How is it built today and how wrong is it?',
  'Lower error than the current method on the last 12 months, measured on your own data.',
  'Train and run models next to the data instead of exporting it to notebooks.'),
 ('analyst','Ask-your-data analyst agent','analysts','analyst questions a month',15000,12000,6.0,700,
  'Which questions wait days for an analyst?|Which metric definitions cause arguments?',
  'Correct SQL on 50 agreed questions, using your definitions of each metric.',
  'Business users ask in plain words and get numbers that match finance.'),
 ('feedback','Review and survey text analysis','reviews','reviews a month',120000,800,3.0,250,
  'Who reads customer comments today?|What decision would change if you saw themes weekly?',
  'Themes agree with a human reader on a sample of 400 comments.',
  'Every comment counted, next to the sales data it explains.');

CREATE TABLE opportunities (
 account_id TEXT REFERENCES accounts(id), play_id TEXT REFERENCES plays(id), stage INTEGER, annual_value REAL,
 quarter TEXT, units INTEGER, pain INTEGER, economic_buyer INTEGER, success_criteria INTEGER, account_exec INTEGER,
 sales_engineer INTEGER, security_review INTEGER, field_cto INTEGER, PRIMARY KEY (account_id, play_id));
INSERT INTO opportunities VALUES
 ('meridian','documents',3,192200,'Q1',140000,1,1,1,1,1,0,0),
 ('ashford','analyst',2,141800,'Q1',45000,1,0,0,1,0,0,0),
 ('cobalt','forecasting',4,97200,'Q1',75000,1,1,1,1,1,1,0),
 ('pinecrest','service',5,63900,'Q1',55000,1,1,1,1,1,1,0),
 ('harborline','documents',2,127400,'Q1',90000,1,1,0,1,0,0,0),
 ('northgate','assistant',1,121500,'Q2',55000,1,0,0,1,0,0,0),
 ('brightwater','forecasting',1,70000,'Q2',54000,0,0,0,1,0,0,0);

CREATE TABLE notes (id INTEGER PRIMARY KEY, account_id TEXT REFERENCES accounts(id), text TEXT);
INSERT INTO notes (account_id, text) VALUES
 ('meridian','We cannot go live until extracted claim fields show a confidence score. Adjusters want to review only the low ones.'),
 ('ashford','Finance must see the SQL behind every answer before they trust it. Cost per question needs a hard monthly cap.'),
 ('northgate','Patient data must stay in our region, this is a blocker. We would also like a connector for our clinical document system.'),
 ('harborline','Bills of lading arrive as phone photos and handwriting is common. Accuracy on those scans is poor today.');

CREATE VIEW target_accounts AS
SELECT a.id, a.name, a.industry, a.monthly_credits, a.data_in_platform, a.sponsor, a.sponsor_title, a.renewal_month,
 MIN(30, a.monthly_credits / 500) AS footprint_points,
 a.data_in_platform * 30 / 100 AS data_points,
 CASE WHEN a.sponsor = '' THEN 0 ELSE 20 END AS sponsor_points,
 CASE WHEN a.renewal_month <= 6 THEN 20 ELSE 5 END AS timing_points
FROM accounts a;
