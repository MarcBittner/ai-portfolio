create table service_areas (
  postcode text primary key check (postcode ~ '^[0-9]{5}$'),
  city text not null
);

create table services (
  id uuid primary key default gen_random_uuid(),
  salon_id uuid not null references salons (id) on delete cascade,
  name text not null,
  minutes integer not null check (minutes between 10 and 480),
  price_cents integer not null check (price_cents >= 0)
);

create table appointments (
  id uuid primary key default gen_random_uuid(),
  salon_id uuid not null references salons (id) on delete cascade,
  pet_id uuid not null references pets (id) on delete cascade,
  service_id uuid not null references services (id),
  starts_at timestamptz not null,
  ends_at timestamptz not null,
  status text not null default 'booked' check (status in ('booked', 'done', 'cancelled')),
  check (ends_at > starts_at)
);

create table notes (
  id bigint generated always as identity primary key,
  appointment_id uuid not null references appointments (id) on delete cascade,
  body text not null check (char_length(body) between 1 and 2000),
  created_at timestamptz not null default now()
);

alter table service_areas enable row level security;
alter table services enable row level security;
alter table appointments enable row level security;
alter table notes enable row level security;

-- The same list of postcodes for every salon.
create policy "service_areas_read" on service_areas for select to anon, authenticated using (true);
create policy "services_member" on services for all to authenticated using (is_salon_member(salon_id));
create policy "appointments_member" on appointments for all to authenticated using (is_salon_member(salon_id));
create policy "notes_member" on notes for all to authenticated
  using (exists (select 1 from appointments a where a.id = notes.appointment_id and is_salon_member(a.salon_id)));
