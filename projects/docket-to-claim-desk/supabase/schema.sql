-- Where the demo's records would live in Supabase. The demo itself does not connect to a database.
create table org_members (org_id uuid not null, user_id uuid not null references auth.users, primary key (org_id, user_id));
create table sov_lines (
  org_id uuid not null, id text not null, name text not null,
  unit text not null check (unit in ('cy','lf','sf','ea')),
  rate_cents integer not null check (rate_cents >= 0),
  scheduled numeric not null, prior numeric not null default 0,
  primary key (org_id, id)
);
create table dockets (
  org_id uuid not null, id text not null, work_date date not null, crew text not null,
  line_id text, qty numeric not null check (qty > 0), unit text not null,
  signed_by text, excluded boolean not null default false,
  primary key (org_id, id),
  foreign key (org_id, line_id) references sov_lines (org_id, id)
);
alter table org_members enable row level security;
alter table sov_lines enable row level security;
alter table dockets enable row level security;
create policy own_membership on org_members for select using (user_id = auth.uid());
create policy org_lines on sov_lines for all using (org_id in (select org_id from org_members where user_id = auth.uid()));
create policy org_dockets on dockets for all using (org_id in (select org_id from org_members where user_id = auth.uid()));
