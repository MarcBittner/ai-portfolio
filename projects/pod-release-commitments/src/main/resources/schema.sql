create table pod (id varchar(8) primary key, name varchar(60) not null, lead varchar(40) not null);
create table throughput (pod_id varchar(8) not null references pod, week int not null, points int not null, primary key (pod_id, week));
create table person (name varchar(40) primary key, pod_id varchar(8) not null references pod, senior boolean not null,
  reviews_this_week int not null, days_since_one_on_one int not null, night_pages int not null);
create table commitment (id varchar(8) primary key, pod_id varchar(8) not null references pod, rank_in_pod int not null,
  title varchar(90) not null, outcome varchar(200) not null, points int not null);
create table dependency (commitment_id varchar(8) not null references commitment, needs_id varchar(8) not null references commitment,
  primary key (commitment_id, needs_id));
create table change_request (id varchar(8) primary key, commitment_id varchar(8) not null references commitment, title varchar(120) not null,
  written_by varchar(10) not null, owner varchar(40) not null references person, first_reviewer varchar(40) references person, second_reviewer varchar(40) references person,
  tests_pass boolean not null, sensitive_area varchar(40), ungranted_tool varchar(80));
create table sign_off (workspace varchar(40) not null, change_id varchar(8) not null references change_request,
  reviewer varchar(40) not null references person, at timestamp default current_timestamp, primary key (workspace, change_id, reviewer));
create table deferral (workspace varchar(40) not null, commitment_id varchar(8) not null references commitment,
  at timestamp default current_timestamp, primary key (workspace, commitment_id));
