create table reminders (
  id uuid primary key default gen_random_uuid(),
  salon_id uuid not null references salons (id) on delete cascade,
  customer_id uuid not null references customers (id) on delete cascade,
  message text not null,
  send_at timestamptz not null
);

create table audit_events (
  id bigint generated always as identity primary key,
  salon_id uuid not null references salons (id) on delete cascade,
  action text not null,
  details jsonb not null default '{}',
  created_at timestamptz not null default now()
);

alter table reminders enable row level security;
alter table audit_events enable row level security;

create policy "reminders_read" on reminders for select to authenticated using (is_salon_member(salon_id));
create policy "reminders_add" on reminders for insert to authenticated with check (is_salon_member(salon_id));
create policy "reminders_change" on reminders for update to authenticated using (is_salon_member(salon_id));
create policy "reminders_delete" on reminders for delete to authenticated using (is_salon_member(salon_id));
create policy "audit_events_read" on audit_events for select to authenticated using (is_salon_member(salon_id));
