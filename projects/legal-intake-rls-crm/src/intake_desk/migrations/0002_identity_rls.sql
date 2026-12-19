-- Identity and row-level security.
-- The browser holds no database credential. The API signs "<uid>.<sig>" and puts it in the transaction-local
-- setting app.token; app.uid() recomputes the signature inside the database from a secret the application
-- role cannot read. A client that runs set_config('app.token', ...) itself cannot mint a valid identity.
do $$ begin
  if not exists (select from pg_roles where rolname = 'app_user') then
    create role app_user login nosuperuser nobypassrls;
  end if;
end $$;

create function app.uid() returns uuid language plpgsql stable security definer
set search_path = pg_catalog, app as $$
declare
  t text := current_setting('app.token', true);
  u text; sig text;
begin
  if t is null or t = '' then return null; end if;
  u := split_part(t, '.', 1);
  sig := split_part(t, '.', 2);
  if sig = encode(sha256(convert_to((select v from app.secret where k = 'token') || '.' || u, 'UTF8')), 'hex') then
    return u::uuid;
  end if;
  return null;
exception when others then
  return null;
end $$;

create function app.my_firms() returns setof uuid language sql stable security definer
set search_path = pg_catalog, public as $$
  select firm_id from members where user_id = app.uid()
$$;

create function app.my_write_firms() returns setof uuid language sql stable security definer
set search_path = pg_catalog, public as $$
  select firm_id from members where user_id = app.uid() and role in ('admin', 'intake')
$$;

create function app.my_admin_firms() returns setof uuid language sql stable security definer
set search_path = pg_catalog, public as $$
  select firm_id from members where user_id = app.uid() and role = 'admin'
$$;

-- The slow way to write the same rule, kept for the performance lab: a per-row function call.
create function app.is_member(f uuid) returns boolean language plpgsql stable security definer
set search_path = pg_catalog, public as $$
begin
  return exists (select 1 from members where user_id = app.uid() and firm_id = f);
end $$;

alter table firms enable row level security;
alter table members enable row level security;
alter table leads enable row level security;
alter table activities enable row level security;
alter table playbook enable row level security;
alter table drafts enable row level security;
alter table outbox enable row level security;
alter table conflicts_registry enable row level security;
alter table audit_log enable row level security;
alter table firms force row level security;
alter table members force row level security;
alter table leads force row level security;
alter table activities force row level security;
alter table playbook force row level security;
alter table drafts force row level security;
alter table outbox force row level security;
alter table conflicts_registry force row level security;
alter table audit_log force row level security;

create policy firms_read on firms for select to app_user using (id in (select app.my_firms()));
create policy members_read on members for select to app_user using (firm_id in (select app.my_firms()));
create policy playbook_read on playbook for select to app_user using (firm_id in (select app.my_firms()));
create policy conflicts_read on conflicts_registry for select to app_user using (firm_id in (select app.my_firms()));

create policy leads_read on leads for select to app_user using (firm_id in (select app.my_firms()));
create policy leads_insert on leads for insert to app_user with check (firm_id in (select app.my_write_firms()));
create policy leads_update on leads for update to app_user
  using (firm_id in (select app.my_write_firms())) with check (firm_id in (select app.my_write_firms()));

create policy activities_read on activities for select to app_user using (firm_id in (select app.my_firms()));
create policy activities_insert on activities for insert to app_user with check (firm_id in (select app.my_write_firms()));

create policy drafts_read on drafts for select to app_user using (firm_id in (select app.my_firms()));
create policy drafts_insert on drafts for insert to app_user with check (firm_id in (select app.my_write_firms()));
create policy drafts_update on drafts for update to app_user
  using (firm_id in (select app.my_write_firms())) with check (firm_id in (select app.my_write_firms()));

create policy outbox_read on outbox for select to app_user using (firm_id in (select app.my_firms()));
create policy outbox_insert on outbox for insert to app_user with check (firm_id in (select app.my_write_firms()));

create policy audit_read on audit_log for select to app_user using (firm_id in (select app.my_firms()));
create policy audit_insert on audit_log for insert to app_user with check (firm_id in (select app.my_firms()));

-- security_invoker: the view runs with the caller's rights, so the policies above apply through it.
create view lead_board with (security_invoker = true) as
  select firm_id, stage, count(*)::int as n from leads group by firm_id, stage;

grant usage on schema public, app to app_user;
grant execute on function app.uid(), app.my_firms(), app.my_write_firms(), app.my_admin_firms(), app.is_member(uuid) to app_user;
grant select on firms, members, playbook, conflicts_registry, leads, activities, drafts, outbox, audit_log, lead_board to app_user;
grant insert, update on leads to app_user;
grant insert on activities, outbox, audit_log to app_user;
grant insert, update on drafts to app_user;
grant usage on all sequences in schema public to app_user;
