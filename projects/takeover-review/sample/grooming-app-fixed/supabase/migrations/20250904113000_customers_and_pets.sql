create table customers (
  id uuid primary key default gen_random_uuid(),
  salon_id uuid not null references salons (id) on delete cascade,
  full_name text not null,
  email text,
  phone text,
  created_at timestamptz not null default now(),
  unique (salon_id, email)
);

create table pets (
  id uuid primary key default gen_random_uuid(),
  customer_id uuid not null references customers (id) on delete cascade,
  name text not null,
  species text not null default 'dog' check (species in ('dog', 'cat', 'rabbit')),
  weight_kg numeric(5, 2) check (weight_kg > 0),
  temperament text
);

create table pet_photos (
  id uuid primary key default gen_random_uuid(),
  pet_id uuid not null references pets (id) on delete cascade,
  url text not null check (url like 'https://%'),
  caption text
);

alter table customers enable row level security;
alter table pets enable row level security;
alter table pet_photos enable row level security;

create policy "customers_read" on customers for select to authenticated using (is_salon_member(salon_id));
create policy "customers_add" on customers for insert to authenticated with check (is_salon_member(salon_id));
create policy "customers_change" on customers for update to authenticated using (is_salon_member(salon_id));
create policy "customers_delete" on customers for delete to authenticated using (is_salon_member(salon_id));

create policy "pets_member" on pets for all to authenticated
  using (exists (select 1 from customers c where c.id = pets.customer_id and is_salon_member(c.salon_id)));
create policy "pet_photos_member" on pet_photos for all to authenticated
  using (exists (
    select 1 from pets p join customers c on c.id = p.customer_id
    where p.id = pet_photos.pet_id and is_salon_member(c.salon_id)
  ));
