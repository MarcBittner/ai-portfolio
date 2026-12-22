drop table if exists slo_bucket, service, incident, incident_event, resident, med_order, med_order_journal, checkpoint, ops_task cascade;

create table service (
  id text primary key, name text not null, product text not null, target double precision not null,
  indicator text not null, position int not null);

create table slo_bucket (
  service_id text not null references service(id), at timestamptz not null, good bigint not null, total bigint not null,
  primary key (service_id, at));

create table incident (
  id serial primary key, service_id text not null references service(id), title text not null,
  opened_at timestamptz not null default now(), level int not null default 0, acked_by text, closed_at timestamptz,
  impact text, root_cause text, action text, action_owner text, action_due date);

create table incident_event (
  id serial primary key, incident_id int not null references incident(id) on delete cascade,
  at timestamptz not null default now(), text text not null);

create table resident (id serial primary key, name text not null, community text not null);

create table med_order (
  id serial primary key, resident_id int not null references resident(id),
  medication text not null, dose text not null, due text not null, active boolean not null default true);

-- Row images of every change, so the table can be rebuilt as of any sequence number.
create table med_order_journal (
  seq bigserial primary key, at timestamptz not null default clock_timestamp(),
  op char(1) not null, order_id int not null, image jsonb);

create or replace function journal_med_order() returns trigger language plpgsql as $$
begin
  if tg_op = 'DELETE' then
    insert into med_order_journal(op, order_id, image) values ('D', old.id, null);
  else
    insert into med_order_journal(op, order_id, image) values (left(tg_op, 1), new.id, to_jsonb(new));
  end if;
  return null;
end $$;

create trigger med_order_journalled after insert or update or delete on med_order
  for each row execute function journal_med_order();

create table checkpoint (
  one boolean primary key default true check (one), seq bigint not null, at timestamptz not null,
  rows int not null, fingerprint text not null, restored_ms int, restored_rows int, matches boolean, swapped boolean not null default false);

create table ops_task (
  id serial primary key, name text not null, team text not null, per_month int not null, minutes int not null,
  runbook boolean not null, alert boolean not null, access boolean not null, owner text not null);
