create table if not exists event (
  id serial primary key, sent_at text not null, record_id text not null, payload text not null,
  status text not null, problems text not null);
create table if not exists record (
  record_id text primary key, revision int not null, title text not null, contributor text not null,
  issued text not null, format text not null, subjects text not null, collection text not null);
create table if not exists rule (name text primary key);
create table if not exists contract_check (id serial primary key, name text unique not null, payload text not null);
create table if not exists timeline (id serial primary key, at text not null, what text not null);
