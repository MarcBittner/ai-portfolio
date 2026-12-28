-- One visitor plays every role, so one private document per topic carries what a role did over to the others.
create table vstate (
  visitor uuid not null default auth.uid() references visitors (id) on delete cascade,
  key text not null check (length(key) between 1 and 60),
  data jsonb not null check (pg_column_size(data) < 60000),
  updated_at timestamptz not null default now(),
  primary key (visitor, key)
);
create table vlog (
  id bigserial primary key,
  visitor uuid not null default auth.uid() references visitors (id) on delete cascade,
  day int not null, actor text not null, kind text not null, ref text, text text not null check (length(text) < 600),
  at timestamptz not null default now()
);
create index on vlog (visitor, id desc);

alter table vstate enable row level security;
alter table vlog enable row level security;
revoke all on vstate, vlog from anon, authenticated;
revoke all on sequence vlog_id_seq from anon, authenticated;
grant all on vstate, vlog to service_role;
grant all on sequence vlog_id_seq to service_role;
grant select, insert, update, delete on vstate, vlog to authenticated;
grant usage on sequence vlog_id_seq to authenticated;
create policy vstate_own on vstate for all to authenticated using (visitor = auth.uid()) with check (visitor = auth.uid());
create policy vlog_own on vlog for all to authenticated using (visitor = auth.uid()) with check (visitor = auth.uid());

create or replace function tpi_reset() returns void
language plpgsql volatile security invoker set search_path = public as $$
begin
  delete from decisions where visitor = auth.uid();
  delete from lists where visitor = auth.uid();
  delete from notes where visitor = auth.uid();
  delete from follows where visitor = auth.uid();
  delete from vstate where visitor = auth.uid();
  delete from vlog where visitor = auth.uid();
  update visitors set day = 1 where id = auth.uid();
end $$;
