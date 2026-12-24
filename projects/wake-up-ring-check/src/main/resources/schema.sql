create table if not exists thing (
  name varchar(40) primary key,
  place varchar(80) not null,
  zone varchar(60) not null,
  online boolean not null,
  session bigint not null,
  phone_push boolean not null,
  doc_version int not null,
  doc_json text not null,
  reported_json text not null
);

create table if not exists alarm (
  id bigint auto_increment primary key,
  thing varchar(40) not null,
  alarm_id varchar(40) not null,
  time varchar(5) not null,
  days varchar(80) not null,
  enabled boolean not null,
  skip_dates varchar(400) not null,
  unique (thing, alarm_id),
  foreign key (thing) references thing (name) on delete cascade
);

create table if not exists delivery (
  id bigint auto_increment primary key,
  thing varchar(40) not null,
  version int not null,
  kind varchar(20) not null,
  firmware varchar(20) not null,
  doc_json text not null,
  status varchar(20) not null,
  attempts int not null,
  sent_at datetime(3) not null,
  index (status, sent_at),
  index (thing, version),
  foreign key (thing) references thing (name) on delete cascade
);

create table if not exists phone_alert (
  id bigint auto_increment primary key,
  thing varchar(40) not null,
  kind varchar(20) not null,
  ring_at datetime(3) not null,
  status varchar(20) not null,
  index (thing, status),
  foreign key (thing) references thing (name) on delete cascade
);

create table if not exists thing_event (
  id bigint auto_increment primary key,
  thing varchar(40) not null,
  at datetime(3) not null,
  text varchar(300) not null,
  index (thing, id),
  foreign key (thing) references thing (name) on delete cascade
);
