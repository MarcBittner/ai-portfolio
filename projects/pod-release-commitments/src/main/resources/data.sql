insert into pod values ('time', 'Time and Labor', 'Rosa Ibarra'), ('acct', 'Project Accounting', 'Dev Anand'), ('crm', 'Pipeline to Project', 'Mara Lindqvist');

insert into throughput values
 ('time',1,9),('time',2,12),('time',3,8),('time',4,11),('time',5,13),('time',6,7),('time',7,10),('time',8,11),
 ('acct',1,10),('acct',2,7),('acct',3,12),('acct',4,6),('acct',5,9),('acct',6,11),('acct',7,8),('acct',8,9),
 ('crm',1,8),('crm',2,9),('crm',3,11),('crm',4,7),('crm',5,10),('crm',6,9),('crm',7,8),('crm',8,10);

insert into person values
 ('Rosa Ibarra','time',true,6,9,0), ('Theo Brandt','time',true,4,12,1), ('Ines Moreau','time',false,2,41,4),
 ('Dev Anand','acct',true,12,8,2), ('Priya Raman','acct',true,11,15,3), ('Cal Okafor','acct',false,3,36,1),
 ('Mara Lindqvist','crm',true,5,6,0), ('Jun Sato','crm',true,3,13,0), ('Beto Ruiz','crm',false,2,19,1);

insert into commitment values
 ('T1','time',1,'Timesheet correction audit trail','Every change to a signed timesheet keeps who, when and why',24),
 ('T2','time',2,'Labor category rules on time entry','People cannot charge a category the contract does not allow',26),
 ('T3','time',3,'Mobile time entry reminders','Fewer late timesheets at period close',16),
 ('A1','acct',1,'Indirect rate pools','Fringe and overhead rates apply to project costs the same way every period',22),
 ('A2','acct',2,'Progress billing on project invoices','Invoices show billed to date against contract value',20),
 ('A3','acct',3,'Cost report export','Controllers stop rebuilding the monthly report by hand',14),
 ('C1','crm',1,'Won opportunity creates the project','No retyping between the sales pipeline and project setup',20),
 ('C2','crm',2,'Backlog forecast from the pipeline','Leaders see booked and likely revenue by quarter',22),
 ('C3','crm',3,'Saved pipeline views','Capture managers keep their own filters',10);

insert into dependency values ('A1','T1'), ('A2','A1'), ('C2','A1'), ('A3','A2');

insert into change_request values
 ('CH-101','T1','Store previous value on every timesheet edit','agent','Ines Moreau','Rosa Ibarra','Theo Brandt',true,'Labor audit trail',null),
 ('CH-102','T1','Show the edit history to approvers','agent','Ines Moreau','Theo Brandt',null,true,null,null),
 ('CH-103','T2','Check labor category against the contract','human','Ines Moreau','Rosa Ibarra',null,true,null,null),
 ('CH-201','A1','Post fringe and overhead to the ledger','agent','Cal Okafor','Priya Raman',null,true,'Money posting',null),
 ('CH-202','A1','Rate table editor','agent','Cal Okafor',null,null,true,null,null),
 ('CH-203','A2','Billed to date on the invoice','human','Priya Raman','Dev Anand',null,true,'Money posting',null),
 ('CH-204','A3','Export job for the cost report','agent','Cal Okafor','Dev Anand',null,false,null,null),
 ('CH-301','C1','Create the project when a deal is won','agent','Beto Ruiz','Jun Sato',null,true,null,'Production database, read and write'),
 ('CH-302','C2','Quarterly backlog query','agent','Beto Ruiz','Mara Lindqvist',null,true,null,null),
 ('CH-303','C3','Save and reload filters','human','Beto Ruiz','Jun Sato',null,true,null,null);
