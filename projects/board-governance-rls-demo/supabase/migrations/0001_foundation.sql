-- Tenant isolation, role checks and a hash-chained audit log for the board workspace.
-- Written for Supabase: relies on auth.users and auth.uid(), and on the `authenticated` role.

create extension if not exists pgcrypto;
create schema if not exists app;

create table public.orgs (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  kind text not null check (kind in ('board', 'funder'))
);

create table public.memberships (
  user_id uuid primary key references auth.users (id) on delete cascade,
  org_id uuid not null references public.orgs (id),
  name text not null,
  role text not null check (role in ('chair', 'secretary', 'member', 'observer', 'funder_viewer'))
);

create table public.grants (
  funder_org uuid not null references public.orgs (id),
  grantee_org uuid not null references public.orgs (id),
  primary key (funder_org, grantee_org)
);

create table public.meetings (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references public.orgs (id),
  title text not null,
  held_on date not null,
  shared boolean not null default false,
  summary text,
  summary_source text check (summary_source in ('model', 'deterministic'))
);

create table public.lines (
  id uuid primary key default gen_random_uuid(),
  meeting_id uuid not null references public.meetings (id) on delete cascade,
  org_id uuid not null references public.orgs (id),
  n int not null,
  speaker text not null,
  body text not null,
  unique (meeting_id, n)
);

create table public.items (
  id uuid primary key default gen_random_uuid(),
  meeting_id uuid not null references public.meetings (id) on delete cascade,
  org_id uuid not null references public.orgs (id),
  line_n int not null,
  body text not null,
  owner_id uuid references public.memberships (user_id),
  due date,
  state text not null default 'proposed' check (state in ('proposed', 'accepted', 'rejected')),
  source text not null default 'ai' check (source in ('ai', 'human')),
  done boolean not null default false
);

create table public.audit_log (
  org_id uuid not null references public.orgs (id),
  seq bigint not null,
  at timestamptz not null default now(),
  actor uuid,
  action text not null,
  target uuid,
  ai boolean not null default false,
  detail text,
  prev_hash text not null,
  hash text not null,
  primary key (org_id, seq)
);

create index on public.lines (meeting_id);
create index on public.items (meeting_id);
create index on public.meetings (org_id);

create function app.my_org() returns uuid
  language sql stable security definer set search_path = public
  as $$ select org_id from public.memberships where user_id = auth.uid() $$;

create function app.my_role() returns text
  language sql stable security definer set search_path = public
  as $$ select role from public.memberships where user_id = auth.uid() $$;

create function app.can_write() returns boolean
  language sql stable as $$ select app.my_role() in ('chair', 'secretary') $$;

create function app.write_audit(p_org uuid, p_action text, p_target uuid, p_ai boolean,
                                p_detail text)
  returns void language plpgsql security definer set search_path = public, extensions, pg_catalog
as $$
declare
  last_seq bigint;
  last_hash text;
  next_at timestamptz := now();
begin
  perform pg_advisory_xact_lock(hashtext(p_org::text));
  select seq, hash into last_seq, last_hash from public.audit_log
    where org_id = p_org order by seq desc limit 1;
  last_seq := coalesce(last_seq, 0) + 1;
  last_hash := coalesce(last_hash, 'genesis');
  insert into public.audit_log (org_id, seq, at, actor, action, target, ai, detail, prev_hash, hash)
  values (p_org, last_seq, next_at, auth.uid(), p_action, p_target, p_ai, p_detail, last_hash,
          encode(digest(last_hash || p_org::text || last_seq::text || next_at::text
                        || coalesce(auth.uid()::text, '') || p_action || coalesce(p_target::text, '')
                        || p_ai::text || coalesce(p_detail, ''), 'sha256'), 'hex'));
end $$;

create function app.verify_chain(p_org uuid) returns boolean
  language plpgsql security definer set search_path = public, extensions, pg_catalog
as $$
declare
  r record;
  prev text := 'genesis';
begin
  for r in select * from public.audit_log where org_id = p_org order by seq loop
    if r.prev_hash <> prev or r.hash <> encode(digest(prev || r.org_id::text || r.seq::text
         || r.at::text || coalesce(r.actor::text, '') || r.action || coalesce(r.target::text, '')
         || r.ai::text || coalesce(r.detail, ''), 'sha256'), 'hex') then
      return false;
    end if;
    prev := r.hash;
  end loop;
  return true;
end $$;

create function app.audit_item() returns trigger language plpgsql security definer
  set search_path = public as $$
begin
  perform app.write_audit(new.org_id, 'item.' || tg_op, new.id, new.source = 'ai',
                          old.state || ' -> ' || new.state);
  return new;
end $$;

create function app.guard_item_update() returns trigger language plpgsql as $$
begin
  if app.my_role() in ('chair', 'secretary') then
    return new;
  end if;
  if old.owner_id = auth.uid() and (to_jsonb(new) - 'done') = (to_jsonb(old) - 'done') then
    return new;
  end if;
  raise exception 'members may only mark their own items done' using errcode = '42501';
end $$;

create function app.guard_meeting_update() returns trigger language plpgsql as $$
begin
  if new.shared is distinct from old.shared and app.my_role() <> 'chair' then
    raise exception 'only the chair can change sharing' using errcode = '42501';
  end if;
  if new.org_id <> old.org_id then
    raise exception 'a meeting cannot move between organisations' using errcode = '42501';
  end if;
  return new;
end $$;

create trigger items_guard before update on public.items
  for each row execute function app.guard_item_update();
create trigger items_audit after update on public.items
  for each row when (old.state is distinct from new.state) execute function app.audit_item();
create trigger meetings_guard before update on public.meetings
  for each row execute function app.guard_meeting_update();

alter table public.orgs enable row level security;
alter table public.memberships enable row level security;
alter table public.grants enable row level security;
alter table public.meetings enable row level security;
alter table public.lines enable row level security;
alter table public.items enable row level security;
alter table public.audit_log enable row level security;

create policy orgs_read on public.orgs for select to authenticated
  using (id = app.my_org());
create policy memberships_read on public.memberships for select to authenticated
  using (org_id = app.my_org());
create policy grants_read on public.grants for select to authenticated
  using (funder_org = app.my_org());

create policy meetings_read on public.meetings for select to authenticated
  using (org_id = app.my_org()
         or (shared and org_id in (select grantee_org from public.grants
                                    where funder_org = app.my_org())));
create policy meetings_insert on public.meetings for insert to authenticated
  with check (org_id = app.my_org() and app.can_write());
create policy meetings_update on public.meetings for update to authenticated
  using (org_id = app.my_org() and app.can_write())
  with check (org_id = app.my_org() and app.can_write());

create policy lines_read on public.lines for select to authenticated
  using (exists (select 1 from public.meetings m where m.id = meeting_id));
create policy lines_insert on public.lines for insert to authenticated
  with check (org_id = app.my_org() and app.can_write());

create policy items_read on public.items for select to authenticated
  using (exists (select 1 from public.meetings m where m.id = meeting_id));
create policy items_insert on public.items for insert to authenticated
  with check (org_id = app.my_org() and app.can_write());
create policy items_update on public.items for update to authenticated
  using (org_id = app.my_org() and (app.can_write() or owner_id = auth.uid()))
  with check (org_id = app.my_org() and (app.can_write() or owner_id = auth.uid()));

create policy audit_read on public.audit_log for select to authenticated
  using (org_id = app.my_org() and app.my_role() = 'chair');

revoke all on all tables in schema public from anon, authenticated;
grant usage on schema app to authenticated;
grant select on public.orgs, public.memberships, public.grants, public.lines,
  public.audit_log to authenticated;
grant select, insert, update on public.meetings, public.items to authenticated;
grant insert on public.lines to authenticated;
grant execute on function app.verify_chain(uuid) to authenticated;
