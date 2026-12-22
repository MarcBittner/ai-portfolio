drop table if exists sku, account, current_value, applied, issue, run, audit;
create table sku (sku text primary key, style text not null, name text not null);
create table account (id text primary key, name text not null, tier text not null);
create table current_value (
  kind text not null, code text not null, tier text not null default '', amount numeric not null,
  version int not null, run_id int, primary key (kind, code, tier));
create table applied (key text primary key, run_id int not null);
create table run (
  id serial primary key, pipeline text not null, at timestamptz not null default now(), status text not null,
  steps jsonb not null default '[]', applied int not null default 0, unchanged int not null default 0,
  held int not null default 0, rejected int not null default 0);
create table issue (
  id serial primary key, key text not null unique, pipeline text not null, external_id text not null,
  code text not null, tier text not null, amount numeric not null, version int not null, run_id int not null,
  status text not null, reason text not null);
create table audit (id serial primary key, at timestamptz not null default now(), actor text not null, detail text not null);

insert into sku values
 ('POLO-NVY-M','POLO-NVY','Tour pique polo, navy, M'), ('POLO-NVY-L','POLO-NVY','Tour pique polo, navy, L'),
 ('QZIP-GRY-M','QZIP-GRY','Range quarter zip, grey, M'), ('QZIP-GRY-L','QZIP-GRY','Range quarter zip, grey, L'),
 ('CAP-WHT-OS','CAP-WHT','Rope cap, white, one size');
insert into account values
 ('fairway','Fairway Pro Shop','A'), ('coastal','Coastal Resort Golf','B'), ('hillcrest','Hillcrest Country Club','C');
insert into current_value (kind, code, tier, amount, version) values
 ('price','POLO-NVY','A',34.00,1), ('price','POLO-NVY','B',36.00,1), ('price','POLO-NVY','C',38.00,1),
 ('price','QZIP-GRY','A',52.00,1), ('price','QZIP-GRY','B',55.00,1), ('price','QZIP-GRY','C',58.00,1),
 ('price','CAP-WHT','A',14.00,1), ('price','CAP-WHT','B',15.00,1), ('price','CAP-WHT','C',16.00,1),
 ('stock','POLO-NVY-M','',40,1), ('stock','POLO-NVY-L','',12,1), ('stock','QZIP-GRY-M','',25,1),
 ('stock','QZIP-GRY-L','',0,1), ('stock','CAP-WHT-OS','',200,1);
