-- Salons are the paying customers. Members are the people who sign in.
create type member_role as enum ('groomer', 'front_desk', 'owner');

create table salons (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  phone text,
  created_at timestamptz not null default now()
);

create table members (
  salon_id uuid not null references salons (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  role member_role not null default 'groomer',
  display_name text not null,
  primary key (salon_id, user_id)
);

-- Reads members with the owner's rights, so the policies below can use it without looping.
create function is_salon_member(target uuid) returns boolean
language sql stable security definer set search_path = public
as $$
  select exists (select 1 from members where salon_id = target and user_id = auth.uid());
$$;

alter table salons enable row level security;
alter table members enable row level security;

create policy "salons_member" on salons for all to authenticated using (is_salon_member(id)) with check (is_salon_member(id));
create policy "members_member" on members for all to authenticated using (is_salon_member(salon_id)) with check (is_salon_member(salon_id));
